import json
import re
from unittest.mock import patch

from django.contrib.auth.hashers import check_password
from django.core import mail
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from orders.models import Order
from users.models import User
from vendors.models import (
    BranchDispatcherAssignment,
    Vendor,
    VendorBranch,
    VendorConfigurationAuditLog,
    VendorOperationalSettings,
)


class VendorHostnameTests(APITestCase):
    password = "StrongTestPassword!123"

    def setUp(self):
        self.zucchini = Vendor.objects.create(
            business_name="Zucchini",
            hostname="zucchini.localhost",
            contact_person="Zucchini Contact",
            phone_number="0700000001",
            status=Vendor.Status.ACTIVE,
        )
        self.ovanzi = Vendor.objects.create(
            business_name="Ovanzi",
            hostname="ovanzi.localhost",
            contact_person="Ovanzi Contact",
            phone_number="0700000002",
            status=Vendor.Status.ACTIVE,
        )
        self.zucchini_admin = User.objects.create_user(
            phone_number="0700000011",
            password=self.password,
            email="zucchini@example.test",
            first_name="Zucchini",
            last_name="Admin",
            role=User.Role.VENDOR_ADMIN,
            vendor=self.zucchini,
        )
        self.zucchini.vendor_admin = self.zucchini_admin
        self.zucchini.save(update_fields=("vendor_admin",))
        self.order = Order.objects.create(
            vendor=self.zucchini,
            customer_name="Tenant customer",
            customer_phone="0712345678",
            delivery_address="1 Example Road",
            delivery_area="Nairobi",
            created_by=self.zucchini_admin,
        )

    def test_registered_vendor_hostname_resolves_public_branding(self):
        response = self.client.get(
            reverse("vendor-branding"),
            HTTP_HOST="zucchini.localhost",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], str(self.zucchini.pk))
        self.assertEqual(response.data["business_name"], "Zucchini")
        self.assertEqual(response.data["status"], Vendor.Status.ACTIVE)

    def test_unknown_vendor_hostname_is_not_resolved(self):
        response = self.client.get(
            reverse("vendor-branding"),
            HTTP_HOST="unknown.localhost",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_vendor_user_cannot_use_another_vendors_hostname_or_orders(self):
        self.client.force_authenticate(user=self.zucchini_admin)
        response = self.client.get(
            reverse("order-list-create"),
            HTTP_HOST="ovanzi.localhost",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertNotContains(
            response,
            self.order.order_number,
            status_code=status.HTTP_403_FORBIDDEN,
        )

    def test_unknown_tenant_hostname_denies_authenticated_vendor_requests(self):
        self.client.force_authenticate(user=self.zucchini_admin)
        response = self.client.get(
            reverse("order-list-create"),
            HTTP_HOST="unknown.localhost",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_inactive_vendor_hostname_denies_vendor_operations(self):
        self.zucchini.status = Vendor.Status.SUSPENDED
        self.zucchini.save(update_fields=("status",))
        self.client.force_authenticate(user=self.zucchini_admin)
        response = self.client.get(
            reverse("order-list-create"),
            HTTP_HOST="zucchini.localhost",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_vendor_login_is_bound_to_matching_hostname(self):
        response = self.client.post(
            reverse("api_login"),
            {"email": self.zucchini_admin.email, "password": self.password},
            HTTP_HOST="ovanzi.localhost",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class VendorConfigurationEngineTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            phone_number="0700099999", password="StrongTestPassword!123",
            email="config-admin@example.test", first_name="Config", last_name="Admin",
        )
        self.client.force_authenticate(self.admin)

    def vendor_payload(self, name="Config Vendor", **extra):
        return {
            "business_name": name,
            "contact_person": "Contact",
            "phone_number": "0700000022",
            **extra,
        }

    def vendor_admin_payload(self, **overrides):
        payload = {
            "full_name": "Taylor Vendor Admin",
            "email": "taylor.admin@example.test",
            "phone_number": "0700088801",
            "password": "StrongTestPassword!123",
            "confirm_password": "StrongTestPassword!123",
        }
        payload.update(overrides)
        return payload

    def test_vendor_registration_creates_admin_and_existing_otp_flow_authenticates_them(self):
        response = self.client.post(reverse("vendor-list-create"), {
            **self.vendor_payload("Paired Vendor", hostname="paired.localhost", status="ACTIVE"),
            "operational_settings": json.dumps({
                "otp_authentication_enabled": True,
                "vendor_portal_enabled": True,
            }),
            "vendor_admin_account": json.dumps(self.vendor_admin_payload()),
        }, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        vendor = Vendor.objects.get(pk=response.data["id"])
        admin_user = User.objects.get(email="taylor.admin@example.test")
        self.assertEqual(admin_user.role, User.Role.VENDOR_ADMIN)
        self.assertEqual(admin_user.vendor_id, vendor.pk)
        self.assertEqual(vendor.vendor_admin_id, admin_user.pk)
        self.assertNotEqual(admin_user.password, "StrongTestPassword!123")
        self.assertTrue(check_password("StrongTestPassword!123", admin_user.password))
        self.assertNotIn("password", response.data)
        self.assertNotIn("vendor_admin_account", response.data)

        self.client.force_authenticate(user=None)
        login = self.client.post(
            reverse("api_login"),
            {"email": admin_user.email, "password": "StrongTestPassword!123"},
            HTTP_HOST="paired.localhost",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertTrue(login.data["otp_required"])
        self.assertEqual(mail.outbox[-1].to, [admin_user.email])
        code = re.search(r"code is (\d{6})", mail.outbox[-1].body).group(1)
        verified = self.client.post(
            reverse("api_verify_otp"),
            {"challenge_id": login.data["challenge_id"], "otp": code},
            HTTP_HOST="paired.localhost",
        )
        self.assertEqual(verified.status_code, status.HTTP_200_OK)
        self.assertEqual(verified.data["user"]["vendor"]["id"], str(vendor.pk))

    def test_vendor_admin_registration_rejects_password_mismatch_and_duplicate_email(self):
        mismatch = self.client.post(reverse("vendor-list-create"), {
            **self.vendor_payload("Mismatch Vendor"),
            "vendor_admin_account": self.vendor_admin_payload(confirm_password="OtherPassword!123"),
        }, format="json")
        duplicate_email = self.client.post(reverse("vendor-list-create"), {
            **self.vendor_payload("Duplicate Email Vendor"),
            "vendor_admin_account": self.vendor_admin_payload(
                email="CONFIG-ADMIN@example.test", phone_number="0700088802"
            ),
        }, format="json")

        self.assertEqual(mismatch.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(duplicate_email.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Vendor.objects.filter(
            business_name__in=("Mismatch Vendor", "Duplicate Email Vendor")
        ).exists())

    def test_vendor_admin_registration_rejects_existing_admin_assigned_elsewhere(self):
        existing_vendor = Vendor.objects.create(
            business_name="Existing Admin Vendor", contact_person="Contact",
            phone_number="0700000033",
        )
        existing_admin = User.objects.create_user(
            phone_number="0700000034", password="StrongTestPassword!123",
            email="existing-vendor-admin@example.test", first_name="Existing",
            last_name="Admin", role=User.Role.VENDOR_ADMIN, vendor=existing_vendor,
        )
        existing_vendor.vendor_admin = existing_admin
        existing_vendor.save(update_fields=("vendor_admin",))

        response = self.client.post(reverse("vendor-list-create"), {
            **self.vendor_payload("Second Assignment Vendor"),
            "vendor_admin": str(existing_admin.pk),
        }, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Vendor.objects.filter(business_name="Second Assignment Vendor").exists())

    def test_vendor_admin_creation_rolls_back_vendor_if_user_creation_fails(self):
        with patch.object(User.objects, "create_user", side_effect=RuntimeError("creation failed")):
            with self.assertRaises(RuntimeError):
                self.client.post(reverse("vendor-list-create"), {
                    **self.vendor_payload("Rollback Vendor"),
                    "vendor_admin_account": self.vendor_admin_payload(),
                }, format="json")

        self.assertFalse(Vendor.objects.filter(business_name="Rollback Vendor").exists())

    def test_disabled_portal_still_allows_account_creation_but_denies_vendor_access(self):
        response = self.client.post(reverse("vendor-list-create"), {
            **self.vendor_payload("Portal Off Vendor", hostname="portal-off.localhost", status="ACTIVE"),
            "operational_settings": {"vendor_portal_enabled": False},
            "vendor_admin_account": self.vendor_admin_payload(
                email="portal.off@example.test", phone_number="0700088803"
            ),
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        vendor = Vendor.objects.get(pk=response.data["id"])
        admin_user = User.objects.get(email="portal.off@example.test")
        self.client.force_authenticate(admin_user)

        access = self.client.get(
            reverse("vendor-configuration"), HTTP_HOST="portal-off.localhost"
        )
        self.assertEqual(access.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(vendor.vendor_admin_id, admin_user.pk)

    def test_vendor_creation_persists_custom_settings_and_defaults(self):
        response = self.client.post(reverse("vendor-list-create"), {
            **self.vendor_payload(),
            "operational_settings": json.dumps({
                "order_source": "SHOPIFY",
                "order_management": "HYBRID",
                "rider_management": "BOTH",
                "dispatch_management": "VENDOR",
                "delivery_updates": "API",
                "payment_methods": ["MPESA"],
                "otp_authentication_enabled": False,
                "vendor_portal_enabled": False,
            }),
        }, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        vendor = Vendor.objects.get(pk=response.data["id"])
        settings = vendor.operational_settings
        self.assertEqual(settings.order_source, "SHOPIFY")
        self.assertEqual(settings.order_management, "HYBRID")
        self.assertEqual(settings.rider_management, "BOTH")
        self.assertEqual(settings.dispatch_management, "VENDOR")
        self.assertEqual(settings.delivery_updates, "API")
        self.assertEqual(settings.payment_methods, ["MPESA"])
        self.assertFalse(settings.otp_authentication_enabled)
        self.assertFalse(settings.vendor_portal_enabled)
        self.assertEqual(response.data["operational_settings"]["payment_methods"], ["MPESA"])

        defaults = self.client.post(
            reverse("vendor-list-create"), self.vendor_payload("Defaults Vendor"), format="json"
        )
        default_settings = VendorOperationalSettings.objects.get(vendor_id=defaults.data["id"])
        self.assertEqual(default_settings.order_source, "MANUAL")
        self.assertEqual(default_settings.payment_methods, ["COD", "MPESA"])

    def test_invalid_settings_are_rejected(self):
        response = self.client.post(reverse("vendor-list-create"), {
            **self.vendor_payload(),
            "operational_settings": {"order_source": "WHATSAPP"},
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Vendor.objects.filter(business_name="Config Vendor").exists())

        invalid_payment = self.client.post(reverse("vendor-list-create"), {
            **self.vendor_payload("Invalid Payment"),
            "operational_settings": {"payment_methods": [{"bad": "value"}]},
        }, format="json")
        self.assertEqual(invalid_payment.status_code, status.HTTP_400_BAD_REQUEST)

    def test_configuration_edit_persists_without_changing_vendor_status(self):
        vendor = Vendor.objects.create(
            business_name="Pending Config", contact_person="Contact",
            phone_number="0700000023", status=Vendor.Status.SUSPENDED,
        )
        VendorOperationalSettings.objects.create(vendor=vendor)

        response = self.client.patch(reverse("vendor-detail", args=[vendor.pk]), {
            "operational_settings": {"order_source": "CSV", "vendor_portal_enabled": False},
        }, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        vendor.refresh_from_db()
        self.assertEqual(vendor.status, Vendor.Status.SUSPENDED)
        self.assertEqual(vendor.operational_settings.order_source, "CSV")
        self.assertFalse(vendor.operational_settings.vendor_portal_enabled)
        reopened = self.client.get(reverse("vendor-detail", args=[vendor.pk]))
        self.assertEqual(reopened.data["operational_settings"]["order_source"], "CSV")

    def test_legacy_vendor_gets_defaults_and_activation_does_not_require_integration(self):
        vendor = Vendor.objects.create(
            business_name="Legacy Vendor", contact_person="Contact",
            phone_number="0700000024", status=Vendor.Status.PENDING,
        )
        response = self.client.patch(
            reverse("vendor-detail", args=[vendor.pk]),
            {"status": "ACTIVE"}, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        vendor.refresh_from_db()
        self.assertEqual(vendor.status, Vendor.Status.ACTIVE)
        self.assertTrue(vendor.operational_settings.vendor_portal_enabled)
        self.assertEqual(vendor.operational_settings.order_source, "MANUAL")

    def test_activation_rejects_invalid_saved_configuration_without_changing_status(self):
        vendor = Vendor.objects.create(
            business_name="Invalid Legacy", contact_person="Contact",
            phone_number="0700000030", status=Vendor.Status.PENDING,
        )
        settings = VendorOperationalSettings.objects.create(vendor=vendor)
        settings.order_source = "UNKNOWN"
        settings.save(update_fields=("order_source",))

        response = self.client.patch(
            reverse("vendor-detail", args=[vendor.pk]), {"status": "ACTIVE"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        vendor.refresh_from_db()
        self.assertEqual(vendor.status, Vendor.Status.PENDING)

    def test_otp_setting_controls_vendor_admin_login(self):
        vendor = Vendor.objects.create(
            business_name="OTP Optional", contact_person="Contact",
            phone_number="0700000031", status=Vendor.Status.ACTIVE,
        )
        user = User.objects.create_user(
            phone_number="0700000032", password="StrongTestPassword!123",
            email="otp-admin@example.test", first_name="OTP", last_name="Admin",
            role=User.Role.VENDOR_ADMIN, vendor=vendor,
        )
        vendor.vendor_admin = user
        vendor.save(update_fields=("vendor_admin",))
        VendorOperationalSettings.objects.create(vendor=vendor, otp_authentication_enabled=False)

        response = self.client.post(reverse("api_login"), {
            "email": user.email, "password": "StrongTestPassword!123",
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn("otp_required", response.data)
        self.assertIn("token", response.data)

    def test_portal_disabled_vendor_user_cannot_access_vendor_configuration(self):
        vendor = Vendor.objects.create(
            business_name="Portal Disabled", contact_person="Contact",
            phone_number="0700000025", status=Vendor.Status.ACTIVE,
        )
        vendor_user = User.objects.create_user(
            phone_number="0700000026", password="StrongTestPassword!123",
            email="portal-admin@example.test", first_name="Portal", last_name="Admin",
            role=User.Role.VENDOR_ADMIN, vendor=vendor,
        )
        vendor.vendor_admin = vendor_user
        vendor.save(update_fields=("vendor_admin",))
        VendorOperationalSettings.objects.create(vendor=vendor, vendor_portal_enabled=False)
        self.client.force_authenticate(vendor_user)

        response = self.client.get(reverse("vendor-configuration"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        vendor.hostname = "portal-disabled.localhost"
        vendor.save(update_fields=("hostname",))
        login = self.client.post(
            reverse("api_login"),
            {"email": vendor_user.email, "password": "StrongTestPassword!123"},
            HTTP_HOST="portal-disabled.localhost",
        )
        self.assertEqual(login.status_code, status.HTTP_403_FORBIDDEN)

    def test_vendor_admin_cannot_change_super_admin_configuration(self):
        vendor = Vendor.objects.create(
            business_name="Scoped Vendor", contact_person="Contact",
            phone_number="0700000027", status=Vendor.Status.ACTIVE,
        )
        vendor_user = User.objects.create_user(
            phone_number="0700000028", password="StrongTestPassword!123",
            email="scoped-admin@example.test", first_name="Scoped", last_name="Admin",
            role=User.Role.VENDOR_ADMIN, vendor=vendor,
        )
        VendorOperationalSettings.objects.create(vendor=vendor)
        self.client.force_authenticate(vendor_user)

        response = self.client.patch(reverse("vendor-configuration"), {
            "operational_settings": {"vendor_portal_enabled": False},
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        vendor.operational_settings.refresh_from_db()
        self.assertTrue(vendor.operational_settings.vendor_portal_enabled)

    def test_vendor_configuration_reads_remain_bound_to_the_authenticated_vendor(self):
        vendor_a = Vendor.objects.create(
            business_name="Tenant A", contact_person="A", phone_number="0700000041",
            status=Vendor.Status.ACTIVE,
        )
        vendor_b = Vendor.objects.create(
            business_name="Tenant B", contact_person="B", phone_number="0700000042",
            status=Vendor.Status.ACTIVE,
        )
        user_a = User.objects.create_user(
            phone_number="0700000043", password="StrongTestPassword!123",
            email="tenant-a@example.test", first_name="Tenant", last_name="A",
            role=User.Role.VENDOR_ADMIN, vendor=vendor_a,
        )
        VendorOperationalSettings.objects.create(vendor=vendor_a, order_source="CSV")
        VendorOperationalSettings.objects.create(vendor=vendor_b, order_source="SHOPIFY")
        self.client.force_authenticate(user_a)

        response = self.client.get(
            reverse("vendor-configuration"), {"vendor_id": str(vendor_b.pk)}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["vendor"]["id"], str(vendor_a.pk))
        self.assertEqual(response.data["operational_settings"]["order_source"], "CSV")


class BranchDispatcherAssignmentTests(APITestCase):
    password = "StrongTestPassword!123"

    def setUp(self):
        self.vendor = Vendor.objects.create(
            business_name="Branch Vendor",
            contact_person="Contact",
            phone_number="0700000100",
            status=Vendor.Status.ACTIVE,
        )
        self.other_vendor = Vendor.objects.create(
            business_name="Other Branch Vendor",
            contact_person="Other Contact",
            phone_number="0700000101",
            status=Vendor.Status.ACTIVE,
        )
        self.admin = User.objects.create_user(
            phone_number="0700000102", password=self.password,
            first_name="Vendor", last_name="Admin", role=User.Role.VENDOR_ADMIN,
            vendor=self.vendor,
        )
        self.vendor.vendor_admin = self.admin
        self.vendor.save(update_fields=("vendor_admin",))
        self.dispatcher = User.objects.create_user(
            phone_number="0700000103", password=self.password,
            first_name="First", last_name="Dispatcher", role=User.Role.DISPATCHER,
            vendor=self.vendor,
        )
        self.second_dispatcher = User.objects.create_user(
            phone_number="0700000104", password=self.password,
            first_name="Second", last_name="Dispatcher", role=User.Role.DISPATCHER,
            vendor=self.vendor,
        )
        self.foreign_dispatcher = User.objects.create_user(
            phone_number="0700000105", password=self.password,
            first_name="Foreign", last_name="Dispatcher", role=User.Role.DISPATCHER,
            vendor=self.other_vendor,
        )
        self.super_admin = User.objects.create_superuser(
            phone_number="0700000106", password=self.password,
            first_name="Platform", last_name="Admin",
        )

    def branch_payload(self, **overrides):
        return {
            "name": "Westlands",
            "code": "WEST",
            "physical_location": "Westlands, Nairobi",
            "status": "ACTIVE",
            "initial_dispatcher_ids": [str(self.dispatcher.pk)],
            **overrides,
        }

    def create_branch(self, **overrides):
        response = self.client.post(
            reverse("vendor-branches"), self.branch_payload(**overrides), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        return VendorBranch.objects.get(pk=response.data["id"])

    def test_vendor_admin_creates_staffed_branch_and_audits_initial_assignment(self):
        self.client.force_authenticate(self.admin)
        branch = self.create_branch()
        assignment = BranchDispatcherAssignment.objects.get(branch=branch)
        self.assertEqual(assignment.dispatcher, self.dispatcher)
        self.assertEqual(assignment.assigned_by, self.admin)
        self.assertTrue(assignment.is_active)
        audit = self.vendor.configuration_audit_logs.get(
            category="DISPATCHER_ASSIGNMENT",
        )
        self.assertEqual(audit.new_values["dispatcher_id"], str(self.dispatcher.pk))
        self.assertEqual(audit.new_values["branch_id"], str(branch.pk))

    def test_active_branch_requires_dispatcher_and_super_admin_can_manage_branches(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            reverse("vendor-branches"),
            self.branch_payload(initial_dispatcher_ids=[]),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(self.super_admin)
        response = self.client.post(
            f'{reverse("vendor-branches")}?vendor_id={self.vendor.pk}',
            self.branch_payload(name="Platform Branch", code="PLATFORM"),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

    def test_vendor_admin_cannot_assign_foreign_or_inactive_dispatchers(self):
        self.client.force_authenticate(self.admin)
        branch = self.create_branch()
        url = reverse("branch-dispatchers", kwargs={"branch_id": branch.pk})
        foreign = self.client.post(url, {"dispatcher": str(self.foreign_dispatcher.pk)})
        self.assertEqual(foreign.status_code, status.HTTP_400_BAD_REQUEST)
        self.second_dispatcher.is_active = False
        self.second_dispatcher.save(update_fields=("is_active",))
        inactive = self.client.post(url, {"dispatcher": str(self.second_dispatcher.pk)})
        self.assertEqual(inactive.status_code, status.HTTP_400_BAD_REQUEST)

    def test_multiple_dispatchers_per_branch_and_multiple_branches_per_dispatcher(self):
        self.client.force_authenticate(self.admin)
        branch_one = self.create_branch()
        branch_two = self.create_branch(name="CBD", code="CBD")
        assignment_url = reverse("branch-dispatchers", kwargs={"branch_id": branch_one.pk})
        added = self.client.post(assignment_url, {"dispatcher": str(self.second_dispatcher.pk)})
        self.assertEqual(added.status_code, status.HTTP_201_CREATED, added.data)
        self.client.force_authenticate(self.dispatcher)
        assigned_branches = self.client.get(reverse("assigned-branches"))
        self.assertEqual(assigned_branches.status_code, status.HTTP_200_OK)
        self.assertEqual({item["id"] for item in assigned_branches.data}, {str(branch_one.pk), str(branch_two.pk)})
        self.client.force_authenticate(self.admin)
        self.assertEqual(BranchDispatcherAssignment.objects.filter(branch=branch_one, is_active=True).count(), 2)

    def test_cannot_revoke_last_dispatcher_while_active_but_can_suspend_then_revoke(self):
        self.client.force_authenticate(self.admin)
        branch = self.create_branch()
        assignment = BranchDispatcherAssignment.objects.get(branch=branch)
        url = reverse("branch-dispatcher-detail", kwargs={"branch_id": branch.pk, "assignment_id": assignment.pk})
        rejected = self.client.delete(url)
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)
        branch.status = VendorBranch.Status.INACTIVE
        branch.save(update_fields=("status",))
        revoked = self.client.delete(url)
        self.assertEqual(revoked.status_code, status.HTTP_200_OK)
        assignment.refresh_from_db()
        self.assertFalse(assignment.is_active)
        self.assertEqual(assignment.revoked_by, self.admin)
        self.assertIsNotNone(assignment.revoked_at)

    def test_suspended_branch_can_be_reactivated_with_assignment_atomically(self):
        self.client.force_authenticate(self.admin)
        branch = self.create_branch(initial_dispatcher_ids=[] , status="INACTIVE")
        response = self.client.patch(
            reverse("vendor-branch-detail", kwargs={"pk": branch.pk}),
            {"status": "ACTIVE", "initial_dispatcher_ids": [str(self.dispatcher.pk)]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        branch.refresh_from_db()
        self.assertEqual(branch.status, VendorBranch.Status.ACTIVE)
        self.assertTrue(BranchDispatcherAssignment.objects.filter(branch=branch, dispatcher=self.dispatcher, is_active=True).exists())

    def test_super_admin_can_inspect_branches_and_assignments(self):
        self.client.force_authenticate(self.admin)
        branch = self.create_branch()
        self.client.force_authenticate(self.super_admin)
        branches = self.client.get(reverse("vendor-branches"), {"vendor_id": str(self.vendor.pk)})
        self.assertEqual(branches.status_code, status.HTTP_200_OK)
        assignments = self.client.get(
            reverse("branch-dispatchers", kwargs={"branch_id": branch.pk}),
            {"vendor_id": str(self.vendor.pk)},
        )
        self.assertEqual(assignments.status_code, status.HTTP_200_OK)
        self.assertEqual(len(assignments.data), 1)
        assigned = self.client.post(
            f'{reverse("branch-dispatchers", kwargs={"branch_id": branch.pk})}?vendor_id={self.vendor.pk}',
            {"dispatcher": str(self.second_dispatcher.pk)},
            format="json",
        )
        self.assertEqual(assigned.status_code, status.HTTP_201_CREATED, assigned.data)

    def test_vendor_admin_lists_only_all_branches_owned_by_their_vendor(self):
        self.client.force_authenticate(self.admin)
        own_branch = self.create_branch()
        foreign_branch = VendorBranch.objects.create(
            vendor=self.other_vendor,
            name="Other Vendor Branch",
            code="OTHER",
            physical_location="Nairobi",
        )
        self.client.force_authenticate(self.admin)
        response = self.client.get(reverse("vendor-branches"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual({row["id"] for row in response.data}, {str(own_branch.pk)})
        self.assertNotIn(str(foreign_branch.pk), {row["id"] for row in response.data})

    def test_branch_with_assignment_history_cannot_be_deleted(self):
        self.client.force_authenticate(self.admin)
        branch = self.create_branch()
        response = self.client.delete(
            reverse("vendor-branch-detail", kwargs={"pk": branch.pk})
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(VendorBranch.objects.filter(pk=branch.pk).exists())
        self.assertTrue(BranchDispatcherAssignment.objects.filter(branch=branch).exists())

    def test_assignment_revocation_reassignment_history_is_reconstructable(self):
        self.client.force_authenticate(self.admin)
        branch = self.create_branch()
        assignment = BranchDispatcherAssignment.objects.get(branch=branch, dispatcher=self.dispatcher)
        branch_url = reverse("vendor-branch-detail", kwargs={"pk": branch.pk})
        assignment_url = reverse(
            "branch-dispatcher-detail",
            kwargs={"branch_id": branch.pk, "assignment_id": assignment.pk},
        )

        for revocation_number in (1, 2):
            branch.status = VendorBranch.Status.INACTIVE
            branch.save(update_fields=("status",))
            revoke_response = self.client.delete(assignment_url)
            self.assertEqual(revoke_response.status_code, status.HTTP_200_OK, revoke_response.data)
            if revocation_number == 1:
                reactivate = self.client.patch(
                    branch_url,
                    {"status": "ACTIVE", "initial_dispatcher_ids": [str(self.dispatcher.pk)]},
                    format="json",
                )
                self.assertEqual(reactivate.status_code, status.HTTP_200_OK, reactivate.data)

        events = list(
            VendorConfigurationAuditLog.objects.filter(
                vendor=self.vendor,
                category=VendorConfigurationAuditLog.Category.DISPATCHER_ASSIGNMENT,
                record_type="BranchDispatcherAssignment",
                record_id=str(assignment.pk),
            ).order_by("created_at", "pk")
        )
        audit_response = self.client.get(reverse("vendor-configuration-audit"))
        self.assertEqual(audit_response.status_code, status.HTTP_200_OK)
        api_events = [
            event for event in audit_response.data
            if event["record_type"] == "BranchDispatcherAssignment"
            and event["record_id"] == str(assignment.pk)
        ]
        self.assertEqual(len(api_events), 4)
        self.assertEqual([event.new_values["action"] for event in events], ["ASSIGNED", "REVOKED", "ASSIGNED", "REVOKED"])
        self.assertEqual([event["new_values"]["action"] for event in reversed(api_events)], ["ASSIGNED", "REVOKED", "ASSIGNED", "REVOKED"])
        self.assertTrue(all(event.actor_id == self.admin.pk for event in events))
        self.assertTrue(all(event.new_values["branch_id"] == str(branch.pk) for event in events))
        self.assertTrue(all(event.new_values["dispatcher_id"] == str(self.dispatcher.pk) for event in events))
        self.assertTrue(all(event.created_at is not None for event in events))
        first_period_end = events[1].new_values["revoked_at"]
        second_period_end = events[3].new_values["revoked_at"]
        self.assertTrue(first_period_end)
        self.assertTrue(second_period_end)
        self.assertLess(events[0].created_at, events[1].created_at)
        self.assertLess(events[1].created_at, events[2].created_at)
        self.assertLess(events[2].created_at, events[3].created_at)
        assignment.refresh_from_db()
        self.assertEqual({event.record_id for event in events}, {str(assignment.pk)})
        self.assertEqual(assignment.pk, int(events[-1].record_id))
        self.assertFalse(assignment.is_active)
        self.assertIsNotNone(assignment.revoked_at)
