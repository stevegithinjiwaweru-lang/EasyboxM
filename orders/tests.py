from django.urls import reverse
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework import status
from rest_framework.test import APITestCase

from orders.models import Order, OrderAuditLog
from users.models import User
from vendors.models import Vendor


class OrderApiTests(APITestCase):
    password = "StrongTestPassword!123"

    @classmethod
    def setUpTestData(cls):
        cls.vendor_one = Vendor.objects.create(
            business_name="Zucchini",
            contact_person="Vendor One",
            phone_number="0700000001",
            status=Vendor.Status.ACTIVE,
        )
        cls.vendor_two = Vendor.objects.create(
            business_name="Ovanzi",
            contact_person="Vendor Two",
            phone_number="0700000002",
            status=Vendor.Status.ACTIVE,
        )
        cls.super_admin = User.objects.create_user(
            phone_number="0700000010",
            password=cls.password,
            first_name="Easybox",
            last_name="Admin",
            role=User.Role.SUPER_ADMIN,
        )
        cls.vendor_admin = User.objects.create_user(
            phone_number="0700000011",
            password=cls.password,
            email="admin@zucchini.example",
            first_name="Vendor",
            last_name="Admin",
            role=User.Role.VENDOR_ADMIN,
            vendor=cls.vendor_one,
        )
        cls.dispatcher = User.objects.create_user(
            phone_number="0700000012",
            password=cls.password,
            first_name="Vendor",
            last_name="Dispatcher",
            role=User.Role.DISPATCHER,
            vendor=cls.vendor_one,
        )
        cls.other_dispatcher = User.objects.create_user(
            phone_number="0700000013",
            password=cls.password,
            first_name="Other",
            last_name="Dispatcher",
            role=User.Role.DISPATCHER,
            vendor=cls.vendor_two,
        )
        cls.rider = User.objects.create_user(
            phone_number="0700000014",
            password=cls.password,
            first_name="Easybox",
            last_name="Rider",
            role=User.Role.RIDER,
        )
        cls.vendor_one.vendor_admin = cls.vendor_admin
        cls.vendor_one.save(update_fields=("vendor_admin",))

    def setUp(self):
        self.order_one = self.create_order(self.vendor_one, self.dispatcher)
        self.order_two = self.create_order(self.vendor_two, self.other_dispatcher)
        self.order_two.customer_name = "Ovanzi-only customer"
        self.order_two.save(update_fields=("customer_name",))

    def authenticate_as(self, user):
        self.client.force_authenticate(user=user)

    def create_order(self, vendor, actor):
        return Order.objects.create(
            vendor=vendor,
            customer_name="Customer",
            customer_phone="0712345678",
            delivery_address="1 Example Road",
            delivery_area="Nairobi",
            created_by=actor,
            payment_method=Order.PaymentMethod.COD,
        )

    def order_payload(self, vendor):
        return {
            "vendor": str(vendor.pk),
            "customer_name": "New Customer",
            "customer_phone": "0712345679",
            "delivery_address": "2 Example Road",
            "delivery_area": "Nairobi",
            "source": Order.Source.WHATSAPP,
            "store_collection_point": "Westlands store",
            "payment_method": Order.PaymentMethod.MPESA,
            "total_amount": "1200.00",
        }

    def test_orders_require_authentication_and_me_is_protected(self):
        self.assertEqual(
            self.client.get(reverse("order-list-create")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.get(reverse("api_me")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_inactive_accounts_cannot_use_protected_endpoints(self):
        token = Token.objects.create(user=self.dispatcher)
        self.dispatcher.is_active = False
        self.dispatcher.save(update_fields=("is_active",))
        self.client.credentials(HTTP_AUTHORIZATION="Token " + token.key)
        self.assertEqual(
            self.client.get(reverse("api_me")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.client.credentials()
        self.assertEqual(
            self.client.post(
                reverse("api_login"),
                {"phone_number": self.dispatcher.phone_number, "password": self.password},
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_phone_and_vendor_admin_email_login(self):
        phone_response = self.client.post(
            reverse("api_login"),
            {"phone_number": self.vendor_admin.phone_number, "password": self.password},
        )
        self.assertEqual(phone_response.status_code, status.HTTP_200_OK)
        self.assertTrue(phone_response.data["token"])

        email_response = self.client.post(
            reverse("api_login"),
            {"email": self.vendor_admin.email, "password": self.password},
        )
        self.assertEqual(email_response.status_code, status.HTTP_200_OK)
        self.assertEqual(email_response.data["user"]["role"], User.Role.VENDOR_ADMIN)

    def test_duplicate_vendor_admin_emails_fail_closed(self):
        User.objects.create_user(
            phone_number="0700000016",
            password=self.password,
            email=self.vendor_admin.email,
            first_name="Another",
            last_name="Admin",
            role=User.Role.VENDOR_ADMIN,
            vendor=self.vendor_two,
        )
        response = self.client.post(
            reverse("api_login"),
            {"email": self.vendor_admin.email, "password": self.password},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_super_admin_sees_orders_from_all_vendors(self):
        self.authenticate_as(self.super_admin)
        response = self.client.get(reverse("order-list-create"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_vendor_admin_and_dispatcher_are_vendor_scoped(self):
        for user in (self.vendor_admin, self.dispatcher):
            with self.subTest(role=user.role):
                self.authenticate_as(user)
                response = self.client.get(reverse("order-list-create"))
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual([row["id"] for row in response.data], [str(self.order_one.pk)])
                search_response = self.client.get(
                    reverse("order-list-create"),
                    {"search": "Ovanzi-only"},
                )
                self.assertEqual(search_response.status_code, status.HTTP_200_OK)
                self.assertEqual(search_response.data, [])

                foreign_detail = self.client.get(
                    reverse("order-detail", kwargs={"pk": self.order_two.pk})
                )
                self.assertEqual(foreign_detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_order_filters_reject_unknown_values(self):
        self.authenticate_as(self.dispatcher)
        response = self.client.get(
            reverse("order-list-create"),
            {"status": "NOT_A_STATUS"},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_inconsistent_vendor_admin_relationship_fails_closed(self):
        mismatched_admin = User.objects.create_user(
            phone_number="0700000015",
            password=self.password,
            first_name="Mismatched",
            last_name="Admin",
            role=User.Role.VENDOR_ADMIN,
            vendor=self.vendor_one,
        )
        self.authenticate_as(mismatched_admin)
        response = self.client.get(reverse("order-list-create"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_super_admin_can_create_vendor_admin_without_conflicting_assignments(self):
        self.authenticate_as(self.super_admin)
        response = self.client.post(
            reverse("managed-user-list"),
            {
                "phone_number": "0700000022",
                "email": "admin@ovanzi.example",
                "first_name": "Ovanzi",
                "last_name": "Admin",
                "role": User.Role.VENDOR_ADMIN,
                "vendor": str(self.vendor_two.pk),
                "password": self.password,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        created_admin = User.objects.get(pk=response.data["id"])
        self.vendor_two.refresh_from_db()
        self.assertEqual(created_admin.vendor_id, self.vendor_two.pk)
        self.assertEqual(self.vendor_two.vendor_admin_id, created_admin.pk)

    def test_super_admin_cannot_create_conflicting_vendor_admin(self):
        self.vendor_one.vendor_admin = None
        self.vendor_one.save(update_fields=("vendor_admin",))
        existing_admin = User.objects.get(pk=self.vendor_admin.pk)
        self.authenticate_as(self.super_admin)
        response = self.client.post(
            reverse("managed-user-list"),
            {
                "phone_number": "0700000023",
                "email": "second-admin@zucchini.example",
                "first_name": "Second",
                "last_name": "Admin",
                "role": User.Role.VENDOR_ADMIN,
                "vendor": str(self.vendor_one.pk),
                "password": self.password,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(phone_number="0700000023").exists())
        existing_admin.refresh_from_db()
        self.assertEqual(existing_admin.vendor_id, self.vendor_one.pk)

    def test_conflicting_vendor_admin_is_detected_from_vendor_foreign_key(self):
        self.vendor_admin.vendor = None
        self.vendor_admin.save(update_fields=("vendor",))
        self.authenticate_as(self.super_admin)
        response = self.client.post(
            reverse("managed-user-list"),
            {
                "phone_number": "0700000024",
                "email": "second-admin@zucchini.example",
                "first_name": "Second",
                "last_name": "Admin",
                "role": User.Role.VENDOR_ADMIN,
                "vendor": str(self.vendor_one.pk),
                "password": self.password,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(phone_number="0700000024").exists())
        self.vendor_one.refresh_from_db()
        self.assertEqual(self.vendor_one.vendor_admin_id, self.vendor_admin.pk)

    def test_vendor_api_cannot_assign_second_admin_from_user_vendor_link(self):
        self.vendor_one.vendor_admin = None
        self.vendor_one.save(update_fields=("vendor_admin",))
        second_admin = User.objects.create_user(
            phone_number="0700000025",
            password=self.password,
            email="second-admin@zucchini.example",
            first_name="Second",
            last_name="Admin",
            role=User.Role.VENDOR_ADMIN,
        )
        self.authenticate_as(self.super_admin)
        response = self.client.patch(
            reverse("vendor-detail", kwargs={"pk": self.vendor_one.pk}),
            {"vendor_admin": str(second_admin.pk)},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        second_admin.refresh_from_db()
        self.assertIsNone(second_admin.vendor_id)

    def test_vendor_cannot_create_or_update_another_vendors_order(self):
        self.authenticate_as(self.dispatcher)
        create_response = self.client.post(
            reverse("order-list-create"),
            self.order_payload(self.vendor_two),
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_400_BAD_REQUEST)

        update_response = self.client.patch(
            reverse("order-detail", kwargs={"pk": self.order_two.pk}),
            {"customer_name": "Unauthorized"},
            format="json",
        )
        self.assertEqual(update_response.status_code, status.HTTP_404_NOT_FOUND)

        cancel_response = self.client.post(
            reverse("order-cancel", kwargs={"pk": self.order_two.pk})
        )
        self.assertEqual(cancel_response.status_code, status.HTTP_404_NOT_FOUND)
        self.order_two.refresh_from_db()
        self.assertNotEqual(self.order_two.status, Order.Status.CANCELLED)

    def test_dispatcher_can_create_and_edit_orders_with_audit(self):
        self.authenticate_as(self.dispatcher)
        create_response = self.client.post(
            reverse("order-list-create"),
            self.order_payload(self.vendor_one),
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        created = Order.objects.get(pk=create_response.data["id"])
        self.assertTrue(created.order_number.startswith("EBX-"))
        self.assertEqual(created.source, Order.Source.WHATSAPP)
        self.assertTrue(
            OrderAuditLog.objects.filter(
                order=created,
                action=OrderAuditLog.Action.CREATED,
                actor=self.dispatcher,
            ).exists()
        )

        update_response = self.client.patch(
            reverse("order-detail", kwargs={"pk": created.pk}),
            {"customer_name": "Updated Customer"},
            format="json",
        )
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        created.refresh_from_db()
        self.assertEqual(created.customer_name, "Updated Customer")
        edit_log = OrderAuditLog.objects.get(
            order=created,
            action=OrderAuditLog.Action.EDITED,
        )
        self.assertEqual(edit_log.previous_values["customer_name"], "New Customer")
        self.assertEqual(edit_log.new_values["customer_name"], "Updated Customer")

    def test_dispatcher_can_cancel_own_order_and_cancellation_is_audited(self):
        self.authenticate_as(self.dispatcher)
        response = self.client.post(
            reverse("order-cancel", kwargs={"pk": self.order_one.pk})
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.order_one.refresh_from_db()
        self.assertEqual(self.order_one.status, Order.Status.CANCELLED)
        self.assertTrue(
            OrderAuditLog.objects.filter(
                order=self.order_one,
                action=OrderAuditLog.Action.CANCELLED,
                actor=self.dispatcher,
            ).exists()
        )

    def test_dispatcher_can_send_order_for_fulfilment(self):
        self.authenticate_as(self.dispatcher)
        response = self.client.post(
            reverse("order-send-for-fulfilment", kwargs={"pk": self.order_one.pk})
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.order_one.refresh_from_db()
        self.assertEqual(self.order_one.status, Order.Status.READY_FOR_PICKUP)
        self.assertTrue(
            OrderAuditLog.objects.filter(
                order=self.order_one,
                action=OrderAuditLog.Action.FULFILMENT_SENT,
            ).exists()
        )

    def test_only_super_admin_can_assign_rider_and_rider_sees_assigned_orders(self):
        self.authenticate_as(self.dispatcher)
        denied = self.client.post(
            reverse("order-assign-rider", kwargs={"pk": self.order_one.pk}),
            {"rider": str(self.rider.pk)},
            format="json",
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.authenticate_as(self.super_admin)
        assigned = self.client.post(
            reverse("order-assign-rider", kwargs={"pk": self.order_one.pk}),
            {"rider": str(self.rider.pk)},
            format="json",
        )
        self.assertEqual(assigned.status_code, status.HTTP_200_OK)
        self.order_one.refresh_from_db()
        self.assertEqual(self.order_one.rider, self.rider)
        self.assertTrue(
            OrderAuditLog.objects.filter(
                order=self.order_one,
                action=OrderAuditLog.Action.RIDER_ASSIGNED,
            ).exists()
        )

        self.authenticate_as(self.rider)
        response = self.client.get(reverse("order-list-create"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in response.data], [str(self.order_one.pk)])
        self.assertEqual(
            self.client.get(
                reverse("order-detail", kwargs={"pk": self.order_two.pk})
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_rider_can_access_assigned_orders_from_multiple_vendors(self):
        self.authenticate_as(self.super_admin)
        for order in (self.order_one, self.order_two):
            response = self.client.post(
                reverse("order-assign-rider", kwargs={"pk": order.pk}),
                {"rider": str(self.rider.pk)},
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.authenticate_as(self.rider)
        response = self.client.get(reverse("order-list-create"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {row["id"] for row in response.data},
            {str(self.order_one.pk), str(self.order_two.pk)},
        )
        for order in (self.order_one, self.order_two):
            detail = self.client.get(
                reverse("order-detail", kwargs={"pk": order.pk})
            )
            self.assertEqual(detail.status_code, status.HTTP_200_OK)

    def test_rider_can_record_success_and_view_seven_day_history(self):
        self.order_one.status = Order.Status.ASSIGNED
        self.order_one.rider = self.rider
        self.order_one.save(update_fields=("status", "rider"))
        self.authenticate_as(self.rider)

        for next_status in (Order.Status.PICKED_UP, Order.Status.IN_TRANSIT):
            response = self.client.post(
                reverse("rider-delivery-update", kwargs={"pk": self.order_one.pk}),
                {"status": next_status},
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_200_OK)
        completed = self.client.post(
            reverse("rider-delivery-update", kwargs={"pk": self.order_one.pk}),
            {"status": Order.Status.DELIVERED, "delivery_notes": "Handed to customer"},
            format="json",
        )
        self.assertEqual(completed.status_code, status.HTTP_200_OK)
        self.order_one.refresh_from_db()
        self.assertEqual(
            self.order_one.delivery_outcome,
            Order.DeliveryOutcome.SUCCESSFUL,
        )
        history = self.client.get(reverse("rider-delivery-history"))
        self.assertEqual(history.status_code, status.HTTP_200_OK)
        self.assertEqual(len(history.data), 1)
        self.assertTrue(
            OrderAuditLog.objects.filter(
                order=self.order_one,
                action=OrderAuditLog.Action.DELIVERY_UPDATED,
            ).exists()
        )

    def test_seven_day_history_excludes_future_and_missing_completion_times(self):
        now = timezone.now()
        valid = self.order_one
        valid.rider = self.rider
        valid.status = Order.Status.DELIVERED
        valid.delivery_outcome = Order.DeliveryOutcome.SUCCESSFUL
        valid.completed_at = now - timezone.timedelta(days=1)
        valid.save(
            update_fields=("rider", "status", "delivery_outcome", "completed_at")
        )

        future = self.order_two
        future.rider = self.rider
        future.status = Order.Status.DELIVERED
        future.delivery_outcome = Order.DeliveryOutcome.SUCCESSFUL
        future.completed_at = now + timezone.timedelta(minutes=1)
        future.save(
            update_fields=("rider", "status", "delivery_outcome", "completed_at")
        )

        missing_timestamp = self.create_order(self.vendor_one, self.dispatcher)
        missing_timestamp.rider = self.rider
        missing_timestamp.status = Order.Status.FAILED
        missing_timestamp.delivery_outcome = Order.DeliveryOutcome.UNSUCCESSFUL
        missing_timestamp.save(
            update_fields=("rider", "status", "delivery_outcome")
        )

        self.authenticate_as(self.rider)
        response = self.client.get(reverse("rider-delivery-history"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in response.data], [str(valid.pk)])

    def test_rider_can_record_failed_delivery(self):
        self.order_one.status = Order.Status.IN_TRANSIT
        self.order_one.rider = self.rider
        self.order_one.save(update_fields=("status", "rider"))
        self.authenticate_as(self.rider)
        response = self.client.post(
            reverse("rider-delivery-update", kwargs={"pk": self.order_one.pk}),
            {"status": Order.Status.FAILED, "delivery_notes": "Customer unavailable"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.order_one.refresh_from_db()
        self.assertEqual(
            self.order_one.delivery_outcome,
            Order.DeliveryOutcome.UNSUCCESSFUL,
        )
        self.assertIsNotNone(self.order_one.completed_at)

    def test_rider_cannot_update_an_unassigned_order_or_skip_delivery_steps(self):
        self.authenticate_as(self.rider)
        unassigned = self.client.post(
            reverse("rider-delivery-update", kwargs={"pk": self.order_one.pk}),
            {"status": Order.Status.DELIVERED},
            format="json",
        )
        self.assertEqual(unassigned.status_code, status.HTTP_404_NOT_FOUND)

        self.order_one.rider = self.rider
        self.order_one.status = Order.Status.ASSIGNED
        self.order_one.save(update_fields=("rider", "status"))
        skipped = self.client.post(
            reverse("rider-delivery-update", kwargs={"pk": self.order_one.pk}),
            {"status": Order.Status.DELIVERED},
            format="json",
        )
        self.assertEqual(skipped.status_code, status.HTTP_400_BAD_REQUEST)

    def test_rider_registration_activation_and_vendor_user_management(self):
        self.authenticate_as(self.super_admin)
        rider_response = self.client.post(
            reverse("rider-list"),
            {
                "phone_number": "0700000020",
                "email": "new-rider@example.test",
                "first_name": "New",
                "last_name": "Rider",
                "password": self.password,
            },
            format="json",
        )
        self.assertEqual(rider_response.status_code, status.HTTP_201_CREATED)
        new_rider = User.objects.get(pk=rider_response.data["id"])
        self.assertEqual(new_rider.role, User.Role.RIDER)
        self.assertIsNone(new_rider.vendor_id)

        self.authenticate_as(self.vendor_admin)
        user_response = self.client.post(
            reverse("managed-user-list"),
            {
                "phone_number": "0700000021",
                "first_name": "New",
                "last_name": "Dispatcher",
                "role": User.Role.DISPATCHER,
                "password": self.password,
            },
            format="json",
        )
        self.assertEqual(user_response.status_code, status.HTTP_201_CREATED)
        dispatcher = User.objects.get(pk=user_response.data["id"])
        self.assertEqual(dispatcher.vendor_id, self.vendor_one.pk)
        self.assertEqual(dispatcher.role, User.Role.DISPATCHER)

        Token.objects.create(user=dispatcher)
        self.authenticate_as(self.vendor_admin)
        deactivated_dispatcher = self.client.patch(
            reverse("managed-user-detail", kwargs={"pk": dispatcher.pk}),
            {"is_active": False},
            format="json",
        )
        self.assertEqual(deactivated_dispatcher.status_code, status.HTTP_200_OK)
        self.assertFalse(Token.objects.filter(user=dispatcher).exists())

        self.authenticate_as(self.super_admin)
        Token.objects.create(user=new_rider)
        deactivated = self.client.patch(
            reverse("rider-detail", kwargs={"pk": new_rider.pk}),
            {"is_active": False},
            format="json",
        )
        self.assertEqual(deactivated.status_code, status.HTTP_200_OK)
        new_rider.refresh_from_db()
        self.assertFalse(new_rider.is_active)
        self.assertFalse(Token.objects.filter(user=new_rider).exists())
