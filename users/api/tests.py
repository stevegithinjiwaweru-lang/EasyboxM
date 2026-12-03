import re
from datetime import timedelta
from smtplib import SMTPException
from unittest.mock import patch

from django.contrib.auth.hashers import check_password
from django.core.cache import cache
from django.core import mail
from django.db import OperationalError, connection
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from users.models import EmailLoginOTP, User, UserManagementAuditLog
from vendors.models import BranchDispatcherAssignment, Vendor, VendorBranch


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class EmailOTPAuthenticationTests(APITestCase):
    password = "StrongTestPassword!123"

    def setUp(self):
        cache.clear()
        self.super_admin = self.create_user(
            "0700000101",
            "stevegithinjiwaweru@gmail.com",
            User.Role.SUPER_ADMIN,
        )
        self.vendor_admin = self.create_user(
            "0700000102",
            "vendor-admin@example.test",
            User.Role.VENDOR_ADMIN,
        )
        self.dispatcher = self.create_user(
            "0700000103",
            "dispatcher@example.test",
            User.Role.DISPATCHER,
        )
        self.rider = self.create_user(
            "0700000104",
            "rider@example.test",
            User.Role.RIDER,
        )

    def create_user(self, phone_number, email, role, is_active=True):
        return User.objects.create_user(
            phone_number=phone_number,
            password=self.password,
            email=email,
            first_name="Test",
            last_name=role.title(),
            role=role,
            is_active=is_active,
        )

    def begin_email_login(self, user=None, password=None):
        user = user or self.vendor_admin
        response = self.client.post(
            reverse("api_login"),
            {"email": user.email, "password": password or self.password},
        )
        return response

    @staticmethod
    def email_code(message=None):
        message = message or mail.outbox[-1]
        code = message.body.split("code is ", 1)[1].split(".", 1)[0]
        if not re.fullmatch(r"\d{6}", code):
            raise AssertionError("The email did not contain a six-digit OTP.")
        return code

    def verify(self, challenge_id, otp):
        return self.client.post(
            reverse("api_verify_otp"),
            {"challenge_id": str(challenge_id), "otp": otp},
        )

    def test_correct_password_sends_hashed_otp_without_issuing_token(self):
        previous_token = Token.objects.create(user=self.vendor_admin)
        response = self.begin_email_login()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["otp_required"])
        self.assertNotIn("token", response.data)
        self.assertNotIn("otp", response.data)
        self.assertNotIn("password", response.data)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.vendor_admin.email])
        challenge = EmailLoginOTP.objects.get(user=self.vendor_admin)
        code = self.email_code()
        self.assertNotEqual(challenge.code_hash, code)
        self.assertTrue(check_password(code, challenge.code_hash))
        self.assertFalse(Token.objects.filter(user=self.vendor_admin).exists())
        verified = self.verify(response.data["challenge_id"], code)
        self.assertEqual(verified.status_code, status.HTTP_200_OK)
        self.assertNotEqual(previous_token.key, verified.data["token"])

    def test_otp_email_is_sent_after_database_transaction_commits(self):
        savepoint_depths = []
        baseline_depth = len(connection.savepoint_ids)

        def send_without_open_transaction(*args, **kwargs):
            savepoint_depths.append(len(connection.savepoint_ids))
            return 1

        with patch("users.api.otp.send_mail", side_effect=send_without_open_transaction):
            response = self.begin_email_login()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(savepoint_depths, [baseline_depth])

    def test_incorrect_password_is_rejected_without_disclosing_account_existence(self):
        known_email = self.begin_email_login(password="incorrect")
        unknown_email = self.client.post(
            reverse("api_login"),
            {"email": "unknown@example.test", "password": "incorrect"},
        )

        self.assertEqual(known_email.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(known_email.data, unknown_email.data)
        self.assertEqual(mail.outbox, [])

    def test_correct_otp_issues_a_token(self):
        login = self.begin_email_login()
        response = self.verify(login.data["challenge_id"], self.email_code())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["token"])
        self.assertNotIn("password", response.data)
        self.assertTrue(Token.objects.filter(user=self.vendor_admin).exists())

    def test_logout_deletes_token_and_prevents_subsequent_authentication(self):
        token = Token.objects.create(user=self.dispatcher)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

        response = self.client.post(reverse("api_logout"))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(response.data, None)
        self.assertFalse(Token.objects.filter(pk=token.pk).exists())
        self.assertEqual(
            self.client.get(reverse("api_me")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_password_change_invalidates_existing_tokens(self):
        token = Token.objects.create(user=self.dispatcher)
        self.client.force_authenticate(user=self.super_admin)

        response = self.client.patch(
            reverse("managed-user-detail", kwargs={"pk": self.dispatcher.pk}),
            {"password": "NewStrongPassword!456"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotIn("password", response.data)
        self.dispatcher.refresh_from_db()
        self.assertTrue(self.dispatcher.check_password("NewStrongPassword!456"))
        self.assertFalse(Token.objects.filter(pk=token.pk).exists())
        self.assertTrue(
            UserManagementAuditLog.objects.filter(
                actor=self.super_admin,
                affected_user=self.dispatcher,
                action=UserManagementAuditLog.Action.PASSWORD_CHANGED,
            ).exists()
        )

        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(
            self.client.get(reverse("api_me")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_deactivated_user_cannot_use_previously_issued_token(self):
        token = Token.objects.create(user=self.dispatcher)
        self.client.force_authenticate(user=self.super_admin)

        response = self.client.patch(
            reverse("managed-user-detail", kwargs={"pk": self.dispatcher.pk}),
            {"is_active": False},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(Token.objects.filter(pk=token.pk).exists())
        self.assertTrue(
            UserManagementAuditLog.objects.filter(
                actor=self.super_admin,
                affected_user=self.dispatcher,
                action=UserManagementAuditLog.Action.DEACTIVATED,
            ).exists()
        )
        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(
            self.client.get(reverse("api_me")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_incorrect_otp_is_rejected(self):
        login = self.begin_email_login()
        otp = self.email_code()
        wrong_otp = "000000" if otp != "000000" else "000001"
        response = self.verify(login.data["challenge_id"], wrong_otp)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Token.objects.filter(user=self.vendor_admin).exists())

    def test_expired_otp_is_rejected(self):
        login = self.begin_email_login()
        challenge = EmailLoginOTP.objects.get(user=self.vendor_admin)
        challenge.expires_at = timezone.now() - timedelta(seconds=1)
        challenge.save(update_fields=("expires_at",))

        response = self.verify(login.data["challenge_id"], self.email_code())

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Token.objects.filter(user=self.vendor_admin).exists())

    def test_otp_cannot_be_reused(self):
        login = self.begin_email_login()
        code = self.email_code()

        first_response = self.verify(login.data["challenge_id"], code)
        second_response = self.verify(login.data["challenge_id"], code)

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_five_failed_attempts_invalidate_the_otp(self):
        login = self.begin_email_login()
        challenge_id = login.data["challenge_id"]
        otp = self.email_code()
        wrong_otp = "000000" if otp != "000000" else "000001"

        for _ in range(5):
            response = self.verify(challenge_id, wrong_otp)
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        correct_response = self.verify(challenge_id, self.email_code())
        challenge = EmailLoginOTP.objects.get(user=self.vendor_admin)
        self.assertEqual(correct_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(challenge.attempts, 5)
        self.assertFalse(Token.objects.filter(user=self.vendor_admin).exists())

    def test_resend_cooldown_is_enforced_then_allows_resend(self):
        login = self.begin_email_login()
        challenge = EmailLoginOTP.objects.get(user=self.vendor_admin)

        blocked = self.client.post(
            reverse("api_resend_otp"),
            {"challenge_id": login.data["challenge_id"]},
        )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(len(mail.outbox), 1)

        challenge.issued_at = timezone.now() - timedelta(seconds=61)
        challenge.save(update_fields=("issued_at",))
        resent = self.client.post(
            reverse("api_resend_otp"),
            {"challenge_id": login.data["challenge_id"]},
        )
        self.assertEqual(resent.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 2)

    def test_resending_invalidates_the_previous_otp(self):
        with patch(
            "users.api.otp._new_otp",
            side_effect=("123456", "654321"),
        ):
            login = self.begin_email_login()
            original_code = self.email_code()
            challenge = EmailLoginOTP.objects.get(user=self.vendor_admin)
            challenge.issued_at = timezone.now() - timedelta(seconds=61)
            challenge.save(update_fields=("issued_at",))
            resent = self.client.post(
                reverse("api_resend_otp"),
                {"challenge_id": login.data["challenge_id"]},
            )
        new_code = self.email_code()
        old_code_response = self.verify(login.data["challenge_id"], original_code)
        new_code_response = self.verify(login.data["challenge_id"], new_code)

        self.assertEqual(resent.status_code, status.HTTP_200_OK)
        self.assertEqual(old_code_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(new_code_response.status_code, status.HTTP_200_OK)

    def test_super_admin_must_verify_otp_before_receiving_token(self):
        response = self.begin_email_login(self.super_admin)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["otp_required"])
        self.assertNotIn("token", response.data)
        self.assertEqual(mail.outbox[-1].to, [self.super_admin.email])
        self.assertFalse(Token.objects.filter(user=self.super_admin).exists())

        verified = self.verify(response.data["challenge_id"], self.email_code())

        self.assertEqual(verified.status_code, status.HTTP_200_OK)
        self.assertEqual(verified.data["user"]["role"], User.Role.SUPER_ADMIN)
        self.assertTrue(verified.data["token"])
        self.assertTrue(Token.objects.filter(user=self.super_admin).exists())

    def test_super_admin_incorrect_password_is_rejected(self):
        response = self.begin_email_login(self.super_admin, password="incorrect")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Token.objects.filter(user=self.super_admin).exists())
        self.assertEqual(mail.outbox, [])

    def test_email_login_requires_valid_email_address(self):
        missing_email = self.client.post(
            reverse("api_login"),
            {"password": self.password},
        )
        malformed_email = self.client.post(
            reverse("api_login"),
            {"email": "not-an-email", "password": self.password},
        )

        self.assertEqual(missing_email.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn(
            "Provide either a phone number or an email address.",
            str(missing_email.data),
        )
        self.assertEqual(malformed_email.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", malformed_email.data)

    def test_django_admin_login_remains_phone_based(self):
        self.super_admin.is_staff = True
        self.super_admin.is_superuser = True
        self.super_admin.save(update_fields=("is_staff", "is_superuser"))

        self.assertTrue(
            self.client.login(
                username=self.super_admin.phone_number,
                password=self.password,
            )
        )
        response = self.client.get(reverse("admin:index"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_otp_expires_five_minutes_after_issue(self):
        login = self.begin_email_login()
        challenge = EmailLoginOTP.objects.get(user=self.vendor_admin)

        self.assertEqual(
            challenge.expires_at - challenge.issued_at,
            timedelta(minutes=5),
        )
        self.assertTrue(login.data["otp_required"])

    def test_dispatcher_and_rider_keep_password_only_login(self):
        for user in (self.dispatcher, self.rider):
            with self.subTest(role=user.role):
                response = self.client.post(
                    reverse("api_login"),
                    {
                        "phone_number": user.phone_number,
                        "password": self.password,
                    },
                )
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertTrue(response.data["token"])
                self.assertNotIn("otp_required", response.data)
        self.assertEqual(mail.outbox, [])

    def test_inactive_users_cannot_authenticate(self):
        inactive_admin = self.create_user(
            "0700000105",
            "inactive-admin@example.test",
            User.Role.SUPER_ADMIN,
            is_active=False,
        )
        inactive_dispatcher = self.create_user(
            "0700000106",
            "inactive-dispatcher@example.test",
            User.Role.DISPATCHER,
            is_active=False,
        )

        email_response = self.begin_email_login(inactive_admin)
        phone_response = self.client.post(
            reverse("api_login"),
            {
                "phone_number": inactive_dispatcher.phone_number,
                "password": self.password,
            },
        )

        self.assertEqual(email_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(phone_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(mail.outbox, [])
        self.assertFalse(Token.objects.filter(user=inactive_admin).exists())
        self.assertFalse(Token.objects.filter(user=inactive_dispatcher).exists())

    def test_user_deactivated_after_password_stage_cannot_verify_otp(self):
        login = self.begin_email_login()
        self.vendor_admin.is_active = False
        self.vendor_admin.save(update_fields=("is_active",))

        response = self.verify(login.data["challenge_id"], self.email_code())

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Token.objects.filter(user=self.vendor_admin).exists())

    def test_role_changed_after_otp_issuance_cannot_verify(self):
        login = self.begin_email_login()
        self.vendor_admin.role = User.Role.DISPATCHER
        self.vendor_admin.save(update_fields=("role",))

        response = self.verify(login.data["challenge_id"], self.email_code())

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Token.objects.filter(user=self.vendor_admin).exists())

    def test_otp_must_contain_exactly_six_numeric_digits(self):
        login = self.begin_email_login()
        challenge = EmailLoginOTP.objects.get(user=self.vendor_admin)

        for otp in ("12a456", "12345", "1234567"):
            with self.subTest(otp=otp):
                response = self.verify(login.data["challenge_id"], otp)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        challenge.refresh_from_db()
        self.assertEqual(challenge.attempts, 0)
        self.assertFalse(Token.objects.filter(user=self.vendor_admin).exists())

    def test_repeated_login_attempts_are_throttled_per_account(self):
        responses = [self.begin_email_login() for _ in range(6)]

        self.assertEqual(
            [response.status_code for response in responses],
            [status.HTTP_200_OK] * 5 + [status.HTTP_429_TOO_MANY_REQUESTS],
        )
        self.assertEqual(len(mail.outbox), 5)

    def test_repeated_otp_verification_requests_are_throttled(self):
        login = self.begin_email_login()
        challenge_id = login.data["challenge_id"]
        otp = self.email_code()
        wrong_otp = "000000" if otp != "000000" else "000001"

        responses = [self.verify(challenge_id, wrong_otp) for _ in range(11)]

        self.assertEqual(
            [response.status_code for response in responses],
            [status.HTTP_400_BAD_REQUEST] * 10
            + [status.HTTP_429_TOO_MANY_REQUESTS],
        )

    def test_repeated_resend_requests_are_throttled(self):
        login = self.begin_email_login()
        challenge = EmailLoginOTP.objects.get(user=self.vendor_admin)
        responses = []

        for _ in range(4):
            challenge.issued_at = timezone.now() - timedelta(seconds=61)
            challenge.save(update_fields=("issued_at",))
            responses.append(
                self.client.post(
                    reverse("api_resend_otp"),
                    {"challenge_id": login.data["challenge_id"]},
                )
            )
            challenge.refresh_from_db()

        self.assertEqual(
            [response.status_code for response in responses],
            [status.HTTP_200_OK] * 3 + [status.HTTP_429_TOO_MANY_REQUESTS],
        )
        self.assertEqual(len(mail.outbox), 4)

    def test_email_delivery_failure_rolls_back_the_challenge(self):
        with patch(
            "users.api.otp.send_mail",
            side_effect=SMTPException("SMTP unavailable"),
        ):
            response = self.begin_email_login()

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertFalse(EmailLoginOTP.objects.filter(user=self.vendor_admin).exists())
        self.assertFalse(Token.objects.filter(user=self.vendor_admin).exists())

    def test_smtp_connection_failure_returns_service_unavailable(self):
        with patch(
            "users.api.otp.send_mail",
            side_effect=OSError("SMTP connection unavailable"),
        ):
            response = self.begin_email_login()

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertFalse(EmailLoginOTP.objects.filter(user=self.vendor_admin).exists())
        self.assertFalse(Token.objects.filter(user=self.vendor_admin).exists())

    def test_database_lock_returns_service_unavailable(self):
        with patch(
            "users.api.views.issue_email_otp",
            side_effect=OperationalError("database is locked"),
        ):
            response = self.begin_email_login()

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn("Unable to start verification", response.data["detail"])

    def test_resend_email_failure_preserves_the_previous_code(self):
        login = self.begin_email_login()
        original_code = self.email_code()
        challenge = EmailLoginOTP.objects.get(user=self.vendor_admin)
        challenge.issued_at = timezone.now() - timedelta(seconds=61)
        challenge.save(update_fields=("issued_at",))

        with patch(
            "users.api.otp.send_mail",
            side_effect=SMTPException("SMTP unavailable"),
        ):
            response = self.client.post(
                reverse("api_resend_otp"),
                {"challenge_id": login.data["challenge_id"]},
            )

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        verification = self.verify(login.data["challenge_id"], original_code)
        self.assertEqual(verification.status_code, status.HTTP_200_OK)

    def test_inactive_account_cannot_resend_otp(self):
        login = self.begin_email_login()
        challenge = EmailLoginOTP.objects.get(user=self.vendor_admin)
        self.vendor_admin.is_active = False
        self.vendor_admin.save(update_fields=("is_active",))
        mail_count = len(mail.outbox)
        challenge.issued_at = timezone.now() - timedelta(seconds=61)
        challenge.save(update_fields=("issued_at",))

        response = self.client.post(
            reverse("api_resend_otp"),
            {"challenge_id": login.data["challenge_id"]},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(len(mail.outbox), mail_count)


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class VendorUserManagementTests(APITestCase):
    password = "StrongTestPassword!123"

    def setUp(self):
        self.vendor = Vendor.objects.create(
            business_name="Vendor One",
            contact_person="One Contact",
            phone_number="0700000201",
            status=Vendor.Status.ACTIVE,
        )
        self.other_vendor = Vendor.objects.create(
            business_name="Vendor Two",
            contact_person="Two Contact",
            phone_number="0700000202",
            status=Vendor.Status.ACTIVE,
        )
        self.super_admin = self.create_user(
            "0700000203",
            User.Role.SUPER_ADMIN,
        )
        self.vendor_admin = self.create_user(
            "0700000204",
            User.Role.VENDOR_ADMIN,
            vendor=self.vendor,
        )
        self.other_vendor_admin = self.create_user(
            "0700000205",
            User.Role.VENDOR_ADMIN,
            vendor=self.other_vendor,
        )
        self.vendor.vendor_admin = self.vendor_admin
        self.vendor.save(update_fields=("vendor_admin",))
        self.other_vendor.vendor_admin = self.other_vendor_admin
        self.other_vendor.save(update_fields=("vendor_admin",))
        self.dispatcher = self.create_user(
            "0700000206",
            User.Role.DISPATCHER,
            vendor=self.vendor,
        )
        self.other_dispatcher = self.create_user(
            "0700000207",
            User.Role.DISPATCHER,
            vendor=self.other_vendor,
        )

    def create_user(self, phone_number, role, vendor=None):
        return User.objects.create_user(
            phone_number=phone_number,
            password=self.password,
            first_name="Test",
            last_name=role.title(),
            role=role,
            vendor=vendor,
        )

    @staticmethod
    def managed_users_url():
        return reverse("managed-user-list")

    @staticmethod
    def managed_user_url(user):
        return reverse("managed-user-detail", kwargs={"pk": user.pk})

    def dispatcher_payload(self, **overrides):
        payload = {
            "phone_number": "0700000208",
            "email": "new-dispatcher@example.test",
            "first_name": "New",
            "last_name": "Dispatcher",
            "role": User.Role.DISPATCHER,
            "password": self.password,
        }
        payload.update(overrides)
        return payload

    def test_super_admin_creates_vendor_admin_associated_to_selected_vendor(self):
        unassigned_vendor = Vendor.objects.create(
            business_name="Unassigned Vendor",
            contact_person="No Admin",
            phone_number="0700000210",
            status=Vendor.Status.ACTIVE,
        )
        self.client.force_authenticate(user=self.super_admin)
        response = self.client.post(
            self.managed_users_url(),
            {
                "phone_number": "0700000209",
                "email": "new-admin@example.test",
                "first_name": "Vendor",
                "last_name": "Admin",
                "role": User.Role.VENDOR_ADMIN,
                "vendor": str(unassigned_vendor.pk),
                "password": self.password,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        created_user = User.objects.get(pk=response.data["id"])
        unassigned_vendor.refresh_from_db()
        self.assertEqual(created_user.role, User.Role.VENDOR_ADMIN)
        self.assertEqual(created_user.vendor_id, unassigned_vendor.pk)
        self.assertEqual(unassigned_vendor.vendor_admin_id, created_user.pk)
        audit = UserManagementAuditLog.objects.get(
            affected_user=created_user,
            actor=self.super_admin,
            action=UserManagementAuditLog.Action.CREATED,
        )
        self.assertEqual(audit.new_values["vendor_id"], str(unassigned_vendor.pk))
        self.assertNotIn("password", audit.new_values)

    def test_vendor_admin_creates_and_manages_only_own_dispatchers(self):
        self.client.force_authenticate(user=self.vendor_admin)
        created_response = self.client.post(
            self.managed_users_url(),
            self.dispatcher_payload(),
            format="json",
        )

        self.assertEqual(created_response.status_code, status.HTTP_201_CREATED)
        created_user = User.objects.get(pk=created_response.data["id"])
        self.assertEqual(created_user.role, User.Role.DISPATCHER)
        self.assertEqual(created_user.vendor_id, self.vendor.pk)

        list_response = self.client.get(self.managed_users_url())
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        listed_ids = {row["id"] for row in list_response.data}
        self.assertEqual(
            listed_ids,
            {str(self.vendor_admin.pk), str(self.dispatcher.pk), str(created_user.pk)},
        )

        update_response = self.client.patch(
            self.managed_user_url(created_user),
            {"first_name": "Updated"},
            format="json",
        )
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        created_user.refresh_from_db()
        self.assertEqual(created_user.first_name, "Updated")
        self.assertTrue(
            UserManagementAuditLog.objects.filter(
                affected_user=created_user,
                actor=self.vendor_admin,
                action=UserManagementAuditLog.Action.UPDATED,
            ).exists()
        )
        token = Token.objects.create(user=created_user)
        password_response = self.client.patch(
            self.managed_user_url(created_user),
            {"password": "NewStrongPassword!456"},
            format="json",
        )
        self.assertEqual(password_response.status_code, status.HTTP_200_OK)
        created_user.refresh_from_db()
        self.assertTrue(created_user.check_password("NewStrongPassword!456"))
        self.assertFalse(Token.objects.filter(pk=token.pk).exists())

    def test_vendor_admin_cannot_create_super_admin_or_rider_roles(self):
        self.client.force_authenticate(user=self.vendor_admin)
        for role in (
            User.Role.SUPER_ADMIN,
            User.Role.RIDER,
        ):
            with self.subTest(role=role):
                response = self.client.post(
                    self.managed_users_url(),
                    self.dispatcher_payload(
                        phone_number=f"07000002{10 + len(role)}",
                        role=role,
                    ),
                    format="json",
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(
            User.objects.filter(phone_number__startswith="07000002").exclude(
                pk__in=(
                    self.super_admin.pk,
                    self.vendor_admin.pk,
                    self.other_vendor_admin.pk,
                    self.dispatcher.pk,
                    self.other_dispatcher.pk,
                )
            ).exists()
        )

    def test_vendor_admin_can_create_same_vendor_admin_without_replacing_primary(self):
        self.client.force_authenticate(user=self.vendor_admin)
        response = self.client.post(
            self.managed_users_url(),
            self.dispatcher_payload(
                phone_number="0700000214",
                email="second-vendor-admin@example.test",
                role=User.Role.VENDOR_ADMIN,
            ),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        delegated_admin = User.objects.get(pk=response.data["id"])
        self.assertEqual(delegated_admin.role, User.Role.VENDOR_ADMIN)
        self.assertEqual(delegated_admin.vendor_id, self.vendor.pk)
        self.vendor.refresh_from_db()
        self.assertEqual(self.vendor.vendor_admin_id, self.vendor_admin.pk)
        self.assertTrue(
            UserManagementAuditLog.objects.filter(
                actor=self.vendor_admin,
                affected_user=delegated_admin,
                action=UserManagementAuditLog.Action.CREATED,
            ).exists()
        )

        self.client.force_authenticate(user=delegated_admin)
        branch_response = self.client.get(reverse("vendor-branches"))
        self.assertEqual(branch_response.status_code, status.HTTP_200_OK)

    def test_vendor_admin_account_requires_unique_login_email(self):
        self.client.force_authenticate(user=self.vendor_admin)
        self.vendor_admin.email = "owner@example.test"
        self.vendor_admin.save(update_fields=("email",))
        no_email = self.client.post(
            self.managed_users_url(),
            self.dispatcher_payload(
                phone_number="0700000215",
                email="",
                role=User.Role.VENDOR_ADMIN,
            ),
            format="json",
        )
        duplicate_email = self.client.post(
            self.managed_users_url(),
            self.dispatcher_payload(
                phone_number="0700000216",
                email="OWNER@example.test",
                role=User.Role.VENDOR_ADMIN,
            ),
            format="json",
        )
        self.assertEqual(no_email.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(duplicate_email.status_code, status.HTTP_400_BAD_REQUEST)

    def test_dispatcher_promotion_revokes_branch_assignments_and_audits_role(self):
        branch = VendorBranch.objects.create(
            vendor=self.vendor,
            name="Main",
            code="MAIN",
            physical_location="Nairobi",
            status=VendorBranch.Status.ACTIVE,
        )
        replacement = self.create_user("0700000217", User.Role.DISPATCHER, self.vendor)
        BranchDispatcherAssignment.objects.create(
            branch=branch,
            dispatcher=self.dispatcher,
            assigned_by=self.vendor_admin,
            is_active=True,
        )
        BranchDispatcherAssignment.objects.create(
            branch=branch,
            dispatcher=replacement,
            assigned_by=self.vendor_admin,
            is_active=True,
        )
        self.client.force_authenticate(user=self.vendor_admin)

        response = self.client.patch(
            self.managed_user_url(self.dispatcher),
            {"role": User.Role.VENDOR_ADMIN, "email": "promoted@example.test"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.dispatcher.refresh_from_db()
        assignment = BranchDispatcherAssignment.objects.get(branch=branch, dispatcher=self.dispatcher)
        self.assertEqual(self.dispatcher.role, User.Role.VENDOR_ADMIN)
        self.assertFalse(assignment.is_active)
        self.assertIsNotNone(assignment.revoked_at)
        role_audit = UserManagementAuditLog.objects.get(
            actor=self.vendor_admin,
            affected_user=self.dispatcher,
            action=UserManagementAuditLog.Action.UPDATED,
        )
        self.assertEqual(role_audit.previous_values["role"], User.Role.DISPATCHER)
        self.assertEqual(role_audit.new_values["role"], User.Role.VENDOR_ADMIN)

    def test_vendor_admin_cannot_deactivate_the_only_active_vendor_admin(self):
        self.client.force_authenticate(user=self.vendor_admin)
        response = self.client.patch(
            self.managed_user_url(self.vendor_admin),
            {"is_active": False},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.vendor_admin.refresh_from_db()
        self.assertTrue(self.vendor_admin.is_active)

    def test_vendor_admin_cannot_create_dispatcher_for_another_vendor(self):
        self.client.force_authenticate(user=self.vendor_admin)
        response = self.client.post(
            self.managed_users_url(),
            self.dispatcher_payload(
                phone_number="0700000211",
                vendor=str(self.other_vendor.pk),
            ),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(phone_number="0700000211").exists())

    def test_vendor_admin_cannot_view_modify_or_deactivate_other_vendor_users(self):
        token = Token.objects.create(user=self.other_dispatcher)
        self.client.force_authenticate(user=self.vendor_admin)

        list_response = self.client.get(self.managed_users_url())
        retrieve_response = self.client.get(self.managed_user_url(self.other_dispatcher))
        foreign_admin_response = self.client.get(self.managed_user_url(self.other_vendor_admin))
        update_response = self.client.patch(
            self.managed_user_url(self.other_dispatcher),
            {"first_name": "Unauthorized"},
            format="json",
        )
        deactivate_response = self.client.patch(
            self.managed_user_url(self.other_dispatcher),
            {"is_active": False},
            format="json",
        )

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertNotIn(
            str(self.other_dispatcher.pk),
            {row["id"] for row in list_response.data},
        )
        self.assertEqual(retrieve_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(foreign_admin_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(update_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(deactivate_response.status_code, status.HTTP_404_NOT_FOUND)
        self.other_dispatcher.refresh_from_db()
        self.assertTrue(self.other_dispatcher.is_active)
        self.assertTrue(Token.objects.filter(pk=token.pk).exists())

    def test_vendor_admin_cannot_change_dispatcher_role_or_vendor(self):
        self.client.force_authenticate(user=self.vendor_admin)
        response = self.client.patch(
            self.managed_user_url(self.dispatcher),
            {
                "role": User.Role.VENDOR_ADMIN,
                "vendor": str(self.other_vendor.pk),
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.dispatcher.refresh_from_db()
        self.assertEqual(self.dispatcher.role, User.Role.DISPATCHER)
        self.assertEqual(self.dispatcher.vendor_id, self.vendor.pk)

    def test_super_admin_can_manage_users_across_vendors_and_deactivation_is_audited(self):
        token = Token.objects.create(user=self.other_dispatcher)
        self.client.force_authenticate(user=self.super_admin)

        list_response = self.client.get(self.managed_users_url())
        update_response = self.client.patch(
            self.managed_user_url(self.other_dispatcher),
            {"is_active": False},
            format="json",
        )

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertIn(
            str(self.other_dispatcher.pk),
            {row["id"] for row in list_response.data},
        )
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.other_dispatcher.refresh_from_db()
        self.assertFalse(self.other_dispatcher.is_active)
        self.assertFalse(Token.objects.filter(pk=token.pk).exists())
        self.assertTrue(
            UserManagementAuditLog.objects.filter(
                affected_user=self.other_dispatcher,
                actor=self.super_admin,
                action=UserManagementAuditLog.Action.DEACTIVATED,
                previous_values={"is_active": True},
                new_values={"is_active": False},
            ).exists()
        )

    def test_super_admin_cannot_create_vendor_admin_without_vendor_or_duplicate_one(self):
        self.client.force_authenticate(user=self.super_admin)
        missing_vendor = self.client.post(
            self.managed_users_url(),
            self.dispatcher_payload(
                phone_number="0700000212",
                role=User.Role.VENDOR_ADMIN,
            ),
            format="json",
        )
        duplicate_admin = self.client.post(
            self.managed_users_url(),
            self.dispatcher_payload(
                phone_number="0700000213",
                role=User.Role.VENDOR_ADMIN,
                vendor=str(self.vendor.pk),
            ),
            format="json",
        )

        self.assertEqual(missing_vendor.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(duplicate_admin.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(
            User.objects.filter(phone_number__in=("0700000212", "0700000213")).exists()
        )
