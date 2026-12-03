from io import BytesIO
from unittest.mock import patch

from django.core import mail
from django.core.files.storage import InMemoryStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from rest_framework.authtoken.models import Token
from rest_framework import status
from rest_framework.test import APITestCase
from PIL import Image

from orders.models import Order, OrderAuditLog, RiderDeliveryRecord
from users.models import User
from vendors.models import BranchDispatcherAssignment, Vendor, VendorBranch


class OrderApiTests(APITestCase):
    password = "StrongTestPassword!123"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.photo_field = RiderDeliveryRecord._meta.get_field("photo")
        cls.original_photo_storage = cls.photo_field.storage
        cls.photo_field.storage = InMemoryStorage()

    @classmethod
    def tearDownClass(cls):
        cls.photo_field.storage = cls.original_photo_storage
        super().tearDownClass()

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
        cls.backup_dispatcher = User.objects.create_user(
            phone_number="0700000017",
            password=cls.password,
            first_name="Backup",
            last_name="Dispatcher",
            role=User.Role.DISPATCHER,
            vendor=cls.vendor_one,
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
        cls.branch_one = VendorBranch.objects.create(
            vendor=cls.vendor_one,
            name="Zucchini Main",
            code="ZUC-MAIN",
            physical_location="Nairobi",
        )
        cls.branch_two = VendorBranch.objects.create(
            vendor=cls.vendor_two,
            name="Ovanzi Main",
            code="OVA-MAIN",
            physical_location="Nairobi",
        )
        for branch, dispatcher in (
            (cls.branch_one, cls.dispatcher),
            (cls.branch_one, cls.backup_dispatcher),
            (cls.branch_two, cls.other_dispatcher),
        ):
            BranchDispatcherAssignment.objects.create(
                branch=branch,
                dispatcher=dispatcher,
                assigned_by=cls.vendor_admin,
            )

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
            branch=self.branch_one if vendor.pk == self.vendor_one.pk else self.branch_two,
            customer_name="Customer",
            customer_phone="0712345678",
            delivery_address="1 Example Road",
            delivery_area="Nairobi",
            created_by=actor,
            payment_method=Order.PaymentMethod.COD,
        )

    @staticmethod
    def delivery_photo(image_format="JPEG", extension=None):
        extension = extension or image_format.lower()
        content_type = f"image/{'jpeg' if image_format == 'JPEG' else extension}"
        buffer = BytesIO()
        Image.new("RGB", (2, 2), color="purple").save(buffer, format=image_format)
        return SimpleUploadedFile(
            f"delivery.{extension}",
            buffer.getvalue(),
            content_type=content_type,
        )

    def order_payload(self, vendor):
        return {
            "vendor": str(vendor.pk),
            "branch": str(self.branch_one.pk if vendor.pk == self.vendor_one.pk else self.branch_two.pk),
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

    def test_vendor_admin_email_login_requires_otp(self):
        phone_response = self.client.post(
            reverse("api_login"),
            {"phone_number": self.vendor_admin.phone_number, "password": self.password},
        )
        self.assertEqual(phone_response.status_code, status.HTTP_400_BAD_REQUEST)

        email_response = self.client.post(
            reverse("api_login"),
            {"email": self.vendor_admin.email, "password": self.password},
        )
        self.assertEqual(email_response.status_code, status.HTTP_200_OK)
        self.assertTrue(email_response.data["otp_required"])
        self.assertNotIn("token", email_response.data)
        code = mail.outbox[-1].body.split("code is ", 1)[1].split(".", 1)[0]
        verification_response = self.client.post(
            reverse("api_verify_otp"),
            {"challenge_id": email_response.data["challenge_id"], "otp": code},
        )
        self.assertEqual(verification_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            verification_response.data["user"]["role"],
            User.Role.VENDOR_ADMIN,
        )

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

    def test_dispatcher_scope_is_limited_to_assigned_branch_and_selected_branch(self):
        second_branch = VendorBranch.objects.create(
            vendor=self.vendor_one,
            name="Zucchini East",
            code="ZUC-EAST",
            physical_location="Eastlands",
        )
        BranchDispatcherAssignment.objects.create(
            branch=second_branch,
            dispatcher=self.backup_dispatcher,
            assigned_by=self.vendor_admin,
        )
        branch_order = Order.objects.create(
            vendor=self.vendor_one,
            branch=second_branch,
            customer_name="Other branch",
            customer_phone="0712345000",
            delivery_address="Eastlands",
            delivery_area="Nairobi",
            created_by=self.dispatcher,
        )
        self.authenticate_as(self.dispatcher)
        response = self.client.get(reverse("order-list-create"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in response.data], [str(self.order_one.pk)])
        denied = self.client.get(reverse("order-detail", kwargs={"pk": branch_order.pk}))
        self.assertEqual(denied.status_code, status.HTTP_404_NOT_FOUND)
        manipulated_filter = self.client.get(
            reverse("order-list-create"), {"branch_id": str(second_branch.pk)}
        )
        self.assertEqual(manipulated_filter.status_code, status.HTTP_200_OK)
        self.assertEqual(manipulated_filter.data, [])

    def test_branchless_historical_orders_remain_vendor_admin_visible_but_hidden_from_dispatcher(self):
        self.order_one.branch = None
        self.order_one.save(update_fields=("branch",))
        self.authenticate_as(self.vendor_admin)
        vendor_response = self.client.get(reverse("order-list-create"))
        self.assertEqual(vendor_response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in vendor_response.data], [str(self.order_one.pk)])
        self.authenticate_as(self.dispatcher)
        dispatcher_response = self.client.get(reverse("order-list-create"))
        self.assertEqual(dispatcher_response.status_code, status.HTTP_200_OK)
        self.assertEqual(dispatcher_response.data, [])

    def test_dispatcher_order_creation_requires_an_assigned_branch(self):
        self.authenticate_as(self.dispatcher)
        payload = self.order_payload(self.vendor_one)
        payload.pop("branch")
        response = self.client.post(reverse("order-list-create"), payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_vendor_admin_must_select_an_active_branch_from_own_vendor(self):
        self.authenticate_as(self.vendor_admin)
        created = self.client.post(
            reverse("order-list-create"),
            self.order_payload(self.vendor_one),
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        self.assertEqual(Order.objects.get(pk=created.data["id"]).branch, self.branch_one)

        branchless_payload = self.order_payload(self.vendor_one)
        branchless_payload.pop("branch")
        branchless = self.client.post(
            reverse("order-list-create"), branchless_payload, format="json"
        )
        self.assertEqual(branchless.status_code, status.HTTP_400_BAD_REQUEST)

        foreign_branch_payload = self.order_payload(self.vendor_one)
        foreign_branch_payload["branch"] = str(self.branch_two.pk)
        foreign_branch = self.client.post(
            reverse("order-list-create"), foreign_branch_payload, format="json"
        )
        self.assertEqual(foreign_branch.status_code, status.HTTP_400_BAD_REQUEST)

    def test_super_admin_must_select_matching_vendor_and_active_branch(self):
        self.authenticate_as(self.super_admin)
        payload = self.order_payload(self.vendor_two)
        created = self.client.post(reverse("order-list-create"), payload, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED, created.data)
        saved = Order.objects.get(pk=created.data["id"])
        self.assertEqual(saved.vendor, self.vendor_two)
        self.assertEqual(saved.branch, self.branch_two)

        mismatched = self.order_payload(self.vendor_one)
        mismatched["branch"] = str(self.branch_two.pk)
        response = self.client.post(reverse("order-list-create"), mismatched, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        branchless = self.order_payload(self.vendor_one)
        branchless.pop("branch")
        response = self.client.post(reverse("order-list-create"), branchless, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_dispatcher_cannot_create_for_unassigned_suspended_or_foreign_branch(self):
        unassigned = VendorBranch.objects.create(
            vendor=self.vendor_one,
            name="Unassigned",
            code="UNASSIGNED",
            physical_location="Nairobi",
        )
        self.authenticate_as(self.dispatcher)
        for branch in (unassigned, self.branch_two):
            with self.subTest(branch=branch.name):
                payload = self.order_payload(self.vendor_one)
                payload["branch"] = str(branch.pk)
                response = self.client.post(reverse("order-list-create"), payload, format="json")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        self.branch_one.status = VendorBranch.Status.INACTIVE
        self.branch_one.save(update_fields=("status",))
        response = self.client.post(
            reverse("order-list-create"), self.order_payload(self.vendor_one), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_dispatcher_cannot_create_after_assignment_revocation(self):
        assignment = BranchDispatcherAssignment.objects.get(
            branch=self.branch_one, dispatcher=self.dispatcher
        )
        self.authenticate_as(self.vendor_admin)
        revoked = self.client.delete(reverse(
            "branch-dispatcher-detail",
            kwargs={"branch_id": self.branch_one.pk, "assignment_id": assignment.pk},
        ))
        self.assertEqual(revoked.status_code, status.HTTP_200_OK)
        self.authenticate_as(self.dispatcher)
        response = self.client.post(
            reverse("order-list-create"), self.order_payload(self.vendor_one), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_rider_cannot_create_orders_through_the_api(self):
        self.authenticate_as(self.rider)
        response = self.client.post(
            reverse("order-list-create"), self.order_payload(self.vendor_one), format="json"
        )
        self.assertIn(response.status_code, (status.HTTP_400_BAD_REQUEST, status.HTTP_403_FORBIDDEN))
        self.assertFalse(Order.objects.filter(customer_name="New Customer").exists())

    def test_dispatcher_cannot_make_an_order_branchless(self):
        self.authenticate_as(self.dispatcher)
        response = self.client.patch(
            reverse("order-detail", kwargs={"pk": self.order_one.pk}),
            {"branch": None},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.order_one.refresh_from_db()
        self.assertEqual(self.order_one.branch, self.branch_one)

    def test_dispatcher_deactivation_cannot_leave_an_active_branch_unstaffed(self):
        sole_branch = VendorBranch.objects.create(
            vendor=self.vendor_one,
            name="Zucchini North",
            code="ZUC-NORTH",
            physical_location="North Nairobi",
        )
        BranchDispatcherAssignment.objects.create(
            branch=sole_branch,
            dispatcher=self.dispatcher,
            assigned_by=self.vendor_admin,
        )
        self.authenticate_as(self.vendor_admin)
        response = self.client.patch(
            reverse("managed-user-detail", kwargs={"pk": self.dispatcher.pk}),
            {"is_active": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.dispatcher.refresh_from_db()
        self.assertTrue(self.dispatcher.is_active)

    def test_assignment_revocation_immediately_denies_order_and_reassignment_restores_access(self):
        assignment = BranchDispatcherAssignment.objects.get(
            branch=self.branch_one,
            dispatcher=self.dispatcher,
        )
        self.authenticate_as(self.vendor_admin)
        revoke_url = reverse(
            "branch-dispatcher-detail",
            kwargs={"branch_id": self.branch_one.pk, "assignment_id": assignment.pk},
        )
        revoked = self.client.delete(revoke_url)
        self.assertEqual(revoked.status_code, status.HTTP_200_OK)
        self.authenticate_as(self.dispatcher)
        denied = self.client.get(reverse("order-detail", kwargs={"pk": self.order_one.pk}))
        self.assertEqual(denied.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.get(reverse("assigned-branches")).data, [])
        self.authenticate_as(self.vendor_admin)
        reassigned = self.client.post(
            reverse("branch-dispatchers", kwargs={"branch_id": self.branch_one.pk}),
            {"dispatcher": str(self.dispatcher.pk)},
        )
        self.assertEqual(reassigned.status_code, status.HTTP_201_CREATED)
        self.authenticate_as(self.dispatcher)
        restored = self.client.get(reverse("order-detail", kwargs={"pk": self.order_one.pk}))
        self.assertEqual(restored.status_code, status.HTTP_200_OK)

    def test_order_filters_reject_unknown_values(self):
        self.authenticate_as(self.dispatcher)
        response = self.client.get(
            reverse("order-list-create"),
            {"status": "NOT_A_STATUS"},
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_second_vendor_admin_linked_to_the_same_vendor_has_vendor_scope(self):
        second_admin = User.objects.create_user(
            phone_number="0700000015",
            password=self.password,
            first_name="Additional",
            last_name="Admin",
            role=User.Role.VENDOR_ADMIN,
            vendor=self.vendor_one,
        )
        self.authenticate_as(second_admin)
        response = self.client.get(reverse("order-list-create"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {row["id"] for row in response.data},
            {str(self.order_one.pk)},
        )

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
        self.assertEqual(created.branch, self.branch_one)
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

    def test_cancelling_assigned_order_unassigns_rider_and_audits_both_changes(self):
        self.order_one.status = Order.Status.ASSIGNED
        self.order_one.rider = self.rider
        self.order_one.save(update_fields=("status", "rider"))
        self.authenticate_as(self.dispatcher)

        response = self.client.post(
            reverse("order-cancel", kwargs={"pk": self.order_one.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.order_one.refresh_from_db()
        self.assertEqual(self.order_one.status, Order.Status.CANCELLED)
        self.assertIsNone(self.order_one.rider_id)
        audit = OrderAuditLog.objects.get(
            order=self.order_one,
            action=OrderAuditLog.Action.CANCELLED,
            actor=self.dispatcher,
        )
        self.assertEqual(audit.previous_values["rider_id"], str(self.rider.pk))
        self.assertIsNone(audit.new_values["rider_id"])

    def test_cancellation_after_pickup_or_in_transit_is_rejected_without_changes(self):
        self.authenticate_as(self.dispatcher)
        for current_status in (Order.Status.PICKED_UP, Order.Status.IN_TRANSIT):
            with self.subTest(current_status=current_status):
                self.order_one.status = current_status
                self.order_one.rider = self.rider
                self.order_one.save(update_fields=("status", "rider"))
                audit_count = OrderAuditLog.objects.filter(
                    order=self.order_one
                ).count()

                response = self.client.post(
                    reverse("order-cancel", kwargs={"pk": self.order_one.pk})
                )

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.order_one.refresh_from_db()
                self.assertEqual(self.order_one.status, current_status)
                self.assertEqual(self.order_one.rider_id, self.rider.pk)
                self.assertEqual(
                    OrderAuditLog.objects.filter(order=self.order_one).count(),
                    audit_count,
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
        self.order_one.status = Order.Status.READY_FOR_PICKUP
        self.order_one.save(update_fields=("status",))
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
        for order in (self.order_one, self.order_two):
            order.status = Order.Status.READY_FOR_PICKUP
            order.save(update_fields=("status",))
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
            {
                "status": Order.Status.DELIVERED,
                "delivery_notes": "Handed to customer",
                "photo": self.delivery_photo(),
                "latitude": "-1.286389",
                "longitude": "36.817223",
            },
            format="multipart",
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
        transition_logs = OrderAuditLog.objects.filter(
            order=self.order_one,
            actor=self.rider,
            action=OrderAuditLog.Action.DELIVERY_UPDATED,
        )
        self.assertEqual(transition_logs.count(), 3)
        self.assertEqual(
            {
                (log.previous_values["status"], log.new_values["status"])
                for log in transition_logs
            },
            {
                (Order.Status.ASSIGNED, Order.Status.PICKED_UP),
                (Order.Status.PICKED_UP, Order.Status.IN_TRANSIT),
                (Order.Status.IN_TRANSIT, Order.Status.DELIVERED),
            },
        )
        self.assertEqual(
            str(self.order_one.rider_delivery_record.latitude),
            "-1.286389",
        )
        proof = self.client.get(
            reverse("rider-delivery-record", kwargs={"pk": self.order_one.pk})
        )
        self.assertEqual(proof.status_code, status.HTTP_200_OK)
        self.assertEqual(proof.data["outcome"], "DELIVERED")
        self.assertIn("/delivery-record/photo/", proof.data["photo_url"])
        photo = self.client.get(
            reverse("rider-delivery-photo", kwargs={"pk": self.order_one.pk})
        )
        self.assertEqual(photo.status_code, status.HTTP_200_OK)
        self.assertEqual(photo["Content-Type"], "image/jpeg")
        self.assertEqual(
            photo["Cache-Control"],
            "private, no-store, max-age=0",
        )
        self.assertEqual(photo["Pragma"], "no-cache")
        self.assertEqual(photo["X-Content-Type-Options"], "nosniff")

    def test_delivery_photo_retrieval_preserves_rider_permissions(self):
        record = RiderDeliveryRecord.objects.create(
            order=self.order_one,
            rider=self.rider,
            outcome=RiderDeliveryRecord.Outcome.DELIVERED,
            photo=self.delivery_photo("PNG", extension="jpg"),
            confirmed_at=timezone.now(),
        )
        photo_url = reverse(
            "rider-delivery-photo",
            kwargs={"pk": self.order_one.pk},
        )
        record_url = reverse(
            "rider-delivery-record",
            kwargs={"pk": self.order_one.pk},
        )

        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.get(photo_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.get(record_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        another_rider = User.objects.create_user(
            phone_number="0700000018",
            password=self.password,
            first_name="Another",
            last_name="Rider",
            role=User.Role.RIDER,
        )
        self.authenticate_as(another_rider)
        self.assertEqual(
            self.client.get(photo_url).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(record_url).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.authenticate_as(self.dispatcher)
        self.assertEqual(
            self.client.get(photo_url).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get(record_url).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.authenticate_as(self.rider)
        response = self.client.get(photo_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertEqual(
            response["Cache-Control"],
            "private, no-store, max-age=0",
        )

    def test_rider_acceptance_then_pickup_is_reflected_in_dispatch_summary(self):
        self.order_one.status = Order.Status.ASSIGNED
        self.order_one.rider = self.rider
        self.order_one.save(update_fields=("status", "rider"))
        self.authenticate_as(self.rider)

        accepted = self.client.post(
            reverse("rider-delivery-update", kwargs={"pk": self.order_one.pk}),
            {"status": Order.Status.ACCEPTED},
            format="json",
        )
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        self.assertEqual(accepted.data["status"], Order.Status.ACCEPTED)

        self.authenticate_as(self.dispatcher)
        summary = self.client.get(reverse("vendor-management-summary"))
        self.assertEqual(summary.status_code, status.HTTP_200_OK)
        self.assertEqual(summary.data["out_for_delivery"], 1)
        self.assertEqual(summary.data["active_riders"][0]["assigned_orders"], 1)

        self.authenticate_as(self.rider)
        picked_up = self.client.post(
            reverse("rider-delivery-update", kwargs={"pk": self.order_one.pk}),
            {"status": Order.Status.PICKED_UP},
            format="json",
        )
        self.assertEqual(picked_up.status_code, status.HTTP_200_OK)
        self.assertEqual(picked_up.data["status"], Order.Status.PICKED_UP)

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

    def test_rider_history_only_shows_own_deliveries(self):
        second_rider = User.objects.create_user(
            phone_number="0700000015",
            password=self.password,
            first_name="Second",
            last_name="Rider",
            role=User.Role.RIDER,
        )
        now = timezone.now()
        for order, rider in (
            (self.order_one, self.rider),
            (self.order_two, second_rider),
        ):
            order.rider = rider
            order.status = Order.Status.DELIVERED
            order.delivery_outcome = Order.DeliveryOutcome.SUCCESSFUL
            order.completed_at = now - timezone.timedelta(days=1)
            order.save(
                update_fields=("rider", "status", "delivery_outcome", "completed_at")
            )

        self.authenticate_as(self.rider)
        response = self.client.get(reverse("rider-delivery-history"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in response.data], [str(self.order_one.pk)])

    def test_dispatcher_cannot_access_rider_history(self):
        self.authenticate_as(self.dispatcher)
        response = self.client.get(reverse("rider-delivery-history"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_seven_day_history_excludes_old_deliveries(self):
        self.order_one.rider = self.rider
        self.order_one.status = Order.Status.DELIVERED
        self.order_one.delivery_outcome = Order.DeliveryOutcome.SUCCESSFUL
        self.order_one.completed_at = timezone.now() - timezone.timedelta(days=8)
        self.order_one.save(
            update_fields=("rider", "status", "delivery_outcome", "completed_at")
        )

        self.authenticate_as(self.rider)
        response = self.client.get(reverse("rider-delivery-history"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_rider_availability_and_profile_are_rider_scoped(self):
        self.authenticate_as(self.rider)

        availability = self.client.patch(
            reverse("rider-availability"),
            {"is_available": True},
            format="json",
        )
        self.assertEqual(availability.status_code, status.HTTP_200_OK)
        self.assertTrue(availability.data["is_available"])

        profile = self.client.get(reverse("rider-profile"))
        self.assertEqual(profile.status_code, status.HTTP_200_OK)
        self.assertTrue(profile.data["is_available"])
        self.assertEqual(profile.data["role"], User.Role.RIDER)

        self.authenticate_as(self.super_admin)
        other_role = self.client.patch(
            reverse("rider-availability"),
            {"is_available": False},
            format="json",
        )
        self.assertEqual(other_role.status_code, status.HTTP_403_FORBIDDEN)

    def test_rider_can_record_failed_delivery(self):
        self.order_one.status = Order.Status.IN_TRANSIT
        self.order_one.rider = self.rider
        self.order_one.save(update_fields=("status", "rider"))
        self.authenticate_as(self.rider)
        response = self.client.post(
            reverse("rider-delivery-update", kwargs={"pk": self.order_one.pk}),
            {
                "status": Order.Status.FAILED,
                "failure_reason": "CUSTOMER_UNAVAILABLE",
                "delivery_notes": "Customer unavailable",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.order_one.refresh_from_db()
        self.assertEqual(
            self.order_one.delivery_outcome,
            Order.DeliveryOutcome.UNSUCCESSFUL,
        )
        self.assertIsNotNone(self.order_one.completed_at)
        self.assertEqual(
            self.order_one.rider_delivery_record.failure_reason,
            "CUSTOMER_UNAVAILABLE",
        )

    def test_delivery_completion_requires_photo_and_rejects_duplicate_outcome(self):
        self.order_one.status = Order.Status.IN_TRANSIT
        self.order_one.rider = self.rider
        self.order_one.save(update_fields=("status", "rider"))
        self.authenticate_as(self.rider)

        missing_photo = self.client.post(
            reverse("rider-delivery-update", kwargs={"pk": self.order_one.pk}),
            {"status": Order.Status.DELIVERED},
            format="json",
        )
        self.assertEqual(missing_photo.status_code, status.HTTP_400_BAD_REQUEST)
        self.order_one.refresh_from_db()
        self.assertEqual(self.order_one.status, Order.Status.IN_TRANSIT)

        payload = {
            "status": Order.Status.DELIVERED,
            "photo": self.delivery_photo(),
        }
        completed = self.client.post(
            reverse("rider-delivery-update", kwargs={"pk": self.order_one.pk}),
            payload,
            format="multipart",
        )
        self.assertEqual(completed.status_code, status.HTTP_200_OK)
        record_id = self.order_one.rider_delivery_record.pk
        duplicate = self.client.post(
            reverse("rider-delivery-update", kwargs={"pk": self.order_one.pk}),
            {
                "status": Order.Status.DELIVERED,
                "photo": self.delivery_photo(),
            },
            format="multipart",
        )
        self.assertEqual(duplicate.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.order_one.rider_delivery_record.pk,
            record_id,
        )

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

    def test_rider_assignment_before_ready_for_pickup_is_rejected(self):
        self.authenticate_as(self.super_admin)
        response = self.client.post(
            reverse("order-assign-rider", kwargs={"pk": self.order_one.pk}),
            {"rider": str(self.rider.pk)},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.order_one.refresh_from_db()
        self.assertEqual(self.order_one.status, Order.Status.PENDING)
        self.assertIsNone(self.order_one.rider_id)
        self.assertFalse(
            OrderAuditLog.objects.filter(
                order=self.order_one,
                action=OrderAuditLog.Action.RIDER_ASSIGNED,
            ).exists()
        )

    def test_audit_failure_rolls_back_order_transition(self):
        self.authenticate_as(self.dispatcher)
        with patch(
            "orders.api.views.record_order_audit",
            side_effect=RuntimeError("audit storage failed"),
        ):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    reverse(
                        "order-send-for-fulfilment",
                        kwargs={"pk": self.order_one.pk},
                    )
                )

        self.order_one.refresh_from_db()
        self.assertEqual(self.order_one.status, Order.Status.PENDING)
        self.assertFalse(
            OrderAuditLog.objects.filter(
                order=self.order_one,
                action=OrderAuditLog.Action.FULFILMENT_SENT,
            ).exists()
        )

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

    def test_management_summary_requires_super_admin(self):
        for user in (self.vendor_admin, self.dispatcher, self.rider):
            with self.subTest(role=user.role):
                self.authenticate_as(user)
                response = self.client.get(reverse("management-summary"))
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=None)
        self.client.credentials()
        response = self.client.get(reverse("management-summary"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_super_admin_can_retrieve_management_summary(self):
        self.order_one.status = Order.Status.PENDING
        self.order_one.save(update_fields=("status",))
        self.order_two.status = Order.Status.ASSIGNED
        self.order_two.save(update_fields=("status",))

        processing = self.create_order(self.vendor_one, self.dispatcher)
        processing.status = Order.Status.PROCESSING
        processing.save(update_fields=("status",))

        picked_up = self.create_order(self.vendor_one, self.dispatcher)
        picked_up.status = Order.Status.PICKED_UP
        picked_up.save(update_fields=("status",))

        in_transit = self.create_order(self.vendor_two, self.other_dispatcher)
        in_transit.status = Order.Status.IN_TRANSIT
        in_transit.save(update_fields=("status",))

        delivered = self.create_order(self.vendor_one, self.dispatcher)
        delivered.status = Order.Status.DELIVERED
        delivered.save(update_fields=("status",))

        failed = self.create_order(self.vendor_two, self.other_dispatcher)
        failed.status = Order.Status.FAILED
        failed.save(update_fields=("status",))

        cancelled = self.create_order(self.vendor_one, self.dispatcher)
        cancelled.status = Order.Status.CANCELLED
        cancelled.save(update_fields=("status",))

        Vendor.objects.create(
            business_name="Pending Vendor",
            contact_person="Pending",
            phone_number="0700000021",
            status=Vendor.Status.PENDING,
        )
        Vendor.objects.create(
            business_name="Suspended Vendor",
            contact_person="Suspended",
            phone_number="0700000022",
            status=Vendor.Status.SUSPENDED,
        )

        User.objects.create_user(
            phone_number="0700000023",
            password=self.password,
            first_name="Inactive",
            last_name="Rider",
            role=User.Role.RIDER,
            is_active=False,
        )

        self.authenticate_as(self.super_admin)
        response = self.client.get(reverse("management-summary"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_orders"], 8)
        self.assertEqual(response.data["pending_orders"], 1)
        self.assertEqual(response.data["pending_dispatch_orders"], 2)
        self.assertEqual(response.data["processing_orders"], 1)
        self.assertEqual(response.data["dispatched_orders"], 3)
        self.assertEqual(response.data["delivered_orders"], 1)
        self.assertEqual(response.data["failed_orders"], 1)
        self.assertEqual(response.data["cancelled_orders"], 1)
        self.assertEqual(response.data["total_vendors"], 4)
        self.assertEqual(response.data["active_vendors"], 2)
        self.assertEqual(response.data["pending_vendors"], 1)
        self.assertEqual(response.data["suspended_vendors"], 1)
        self.assertEqual(response.data["total_riders"], 2)
        self.assertEqual(response.data["active_riders"], 1)
        self.assertEqual(response.data["inactive_riders"], 1)
        self.assertEqual(response.data["daily_performance"], [])
        self.assertEqual(
            {vendor["vendor_name"] for vendor in response.data["vendor_performance"]},
            {"Zucchini", "Ovanzi", "Pending Vendor", "Suspended Vendor"},
        )
        self.assertEqual(len(response.data["rider_performance"]), 2)

    def test_management_summary_includes_orders_across_all_vendors(self):
        self.authenticate_as(self.super_admin)
        response = self.client.get(reverse("management-summary"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_orders"], 2)
        self.assertEqual(response.data["pending_orders"], 2)
        self.assertEqual(response.data["pending_dispatch_orders"], 2)

    def test_management_summary_returns_zeroes_when_records_are_empty(self):
        Order.objects.all().delete()
        Vendor.objects.all().delete()
        User.objects.filter(role=User.Role.RIDER).delete()

        self.authenticate_as(self.super_admin)
        response = self.client.get(reverse("management-summary"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_orders"], 0)
        self.assertEqual(response.data["pending_dispatch_orders"], 0)
        self.assertEqual(response.data["vendor_performance"], [])
        self.assertEqual(response.data["daily_performance"], [])
        self.assertEqual(response.data["rider_performance"], [])
        self.assertEqual(response.data["operations_health"], {
            "unassigned_ready_orders": 0,
            "in_progress_deliveries": 0,
            "status": "operational",
        })

    def test_management_summary_filters_history_and_keeps_deactivated_riders(self):
        deactivated_rider = User.objects.create_user(
            phone_number="0700000030",
            password=self.password,
            first_name="Former",
            last_name="Rider",
            role=User.Role.RIDER,
            is_active=False,
        )
        completed = self.create_order(self.vendor_two, self.other_dispatcher)
        completed.rider = deactivated_rider
        completed.status = Order.Status.DELIVERED
        completed.completed_at = timezone.now() - timezone.timedelta(days=1)
        completed.save(update_fields=("rider", "status", "completed_at"))

        current = self.create_order(self.vendor_one, self.dispatcher)
        current.rider = self.rider
        current.status = Order.Status.IN_TRANSIT
        current.save(update_fields=("rider", "status"))

        self.authenticate_as(self.super_admin)
        response = self.client.get(
            reverse("management-summary"),
            {
                "start_date": (timezone.localdate() - timezone.timedelta(days=1)).isoformat(),
                "end_date": timezone.localdate().isoformat(),
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        former_rider = next(
            rider for rider in response.data["rider_performance"]
            if rider["rider_id"] == str(deactivated_rider.pk)
        )
        self.assertFalse(former_rider["is_active"])
        self.assertEqual(former_rider["completed_deliveries"], 1)
        self.assertEqual(response.data["daily_performance"][0]["delivered_orders"], 1)
        self.assertEqual(response.data["operations_health"]["in_progress_deliveries"], 1)
        self.assertEqual(
            next(
                vendor for vendor in response.data["vendor_performance"]
                if vendor["vendor_name"] == "Ovanzi"
            )["success_rate"],
            100.0,
        )

    def test_management_summary_rejects_invalid_date_ranges(self):
        self.authenticate_as(self.super_admin)
        invalid_date = self.client.get(
            reverse("management-summary"),
            {"start_date": "not-a-date"},
        )
        self.assertEqual(invalid_date.status_code, status.HTTP_400_BAD_REQUEST)

        reversed_range = self.client.get(
            reverse("management-summary"),
            {
                "start_date": "2025-02-02",
                "end_date": "2025-02-01",
            },
        )
        self.assertEqual(reversed_range.status_code, status.HTTP_400_BAD_REQUEST)

    def test_vendor_summary_is_scoped_to_the_authenticated_vendor(self):
        self.authenticate_as(self.vendor_admin)

        response = self.client.get(reverse("vendor-management-summary"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["vendor"]["business_name"], "Zucchini")
        self.assertEqual(response.data["total_orders"], 1)
        self.assertEqual(
            {order["id"] for order in response.data["recent_orders"]},
            {str(self.order_one.pk)},
        )

    def test_dispatcher_can_view_own_vendor_summary_but_super_admin_cannot_use_tenant_api(self):
        self.authenticate_as(self.dispatcher)
        dispatcher_response = self.client.get(reverse("vendor-management-summary"))
        self.assertEqual(dispatcher_response.status_code, status.HTTP_200_OK)
        self.assertEqual(dispatcher_response.data["total_orders"], 1)

        self.authenticate_as(self.super_admin)
        admin_response = self.client.get(reverse("vendor-management-summary"))
        self.assertEqual(admin_response.status_code, status.HTTP_403_FORBIDDEN)
