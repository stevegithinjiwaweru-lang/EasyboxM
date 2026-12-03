import secrets
from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.authtoken.models import Token

from users.models import EmailLoginOTP, User

OTP_EXPIRY = timedelta(minutes=5)
OTP_RESEND_COOLDOWN = timedelta(seconds=60)
OTP_MAX_ATTEMPTS = 5
ADMIN_ROLES = (User.Role.SUPER_ADMIN, User.Role.VENDOR_ADMIN)


class OTPChallengeError(Exception):
    pass


class OTPResendCooldown(Exception):
    pass


class OTPDeliveryError(Exception):
    pass


def _new_otp():
    return f"{secrets.randbelow(1_000_000):06d}"


def _email_otp(user, code):
    sent = send_mail(
        subject="Your Easybox login verification code",
        message=(
            f"Your Easybox login verification code is {code}. "
            "It expires in 5 minutes and can only be used once."
        ),
        from_email=None,
        recipient_list=[user.email],
        fail_silently=False,
    )
    if sent != 1:
        raise OTPDeliveryError("The verification email could not be sent.")


@transaction.atomic
def _create_email_otp_challenge(user):
    user = User.objects.select_for_update().get(pk=user.pk)
    if not user.is_active or user.role not in ADMIN_ROLES or not user.email:
        raise OTPChallengeError

    now = timezone.now()
    EmailLoginOTP.objects.filter(user=user).delete()
    code = _new_otp()
    challenge = EmailLoginOTP.objects.create(
        user=user,
        code_hash=make_password(code),
        issued_at=now,
        expires_at=now + OTP_EXPIRY,
    )
    Token.objects.filter(user=user).delete()
    return challenge, user, code


def issue_email_otp(user):
    challenge, user, code = _create_email_otp_challenge(user)
    try:
        _email_otp(user, code)
    except Exception:
        # Only remove the challenge created by this request. A concurrent login
        # may already have replaced it with a newer challenge.
        with transaction.atomic():
            EmailLoginOTP.objects.filter(pk=challenge.pk).delete()
        raise
    return challenge


def resend_email_otp(challenge_id):
    with transaction.atomic():
        try:
            challenge = (
                EmailLoginOTP.objects.select_for_update()
                .select_related("user")
                .get(challenge_id=challenge_id)
            )
        except EmailLoginOTP.DoesNotExist as error:
            raise OTPChallengeError from error

        now = timezone.now()
        if (
            not challenge.user.is_active
            or challenge.user.role not in ADMIN_ROLES
            or challenge.used_at is not None
        ):
            raise OTPChallengeError
        if now - challenge.issued_at < OTP_RESEND_COOLDOWN:
            raise OTPResendCooldown

        previous_state = (
            challenge.code_hash,
            challenge.issued_at,
            challenge.expires_at,
            challenge.attempts,
        )
        code = _new_otp()
        new_code_hash = make_password(code)
        challenge.code_hash = new_code_hash
        challenge.issued_at = now
        challenge.expires_at = now + OTP_EXPIRY
        challenge.attempts = 0
        challenge.save(
            update_fields=("code_hash", "issued_at", "expires_at", "attempts")
        )

    try:
        _email_otp(challenge.user, code)
    except Exception:
        # Restore only if this resend is still current; never overwrite a newer
        # concurrent resend.
        old_hash, old_issued_at, old_expires_at, old_attempts = previous_state
        with transaction.atomic():
            EmailLoginOTP.objects.filter(
                pk=challenge.pk,
                code_hash=new_code_hash,
                issued_at=challenge.issued_at,
            ).update(
                code_hash=old_hash,
                issued_at=old_issued_at,
                expires_at=old_expires_at,
                attempts=old_attempts,
            )
        raise
    return challenge


def verify_email_otp(challenge_id, code):
    try:
        challenge = (
            EmailLoginOTP.objects.select_related("user")
            .get(challenge_id=challenge_id)
        )
    except EmailLoginOTP.DoesNotExist as error:
        raise OTPChallengeError from error

    now = timezone.now()
    if (
        not challenge.user.is_active
        or challenge.user.role not in ADMIN_ROLES
        or challenge.used_at is not None
        or challenge.attempts >= OTP_MAX_ATTEMPTS
        or challenge.expires_at <= now
    ):
        raise OTPChallengeError

    eligible_challenge = EmailLoginOTP.objects.filter(
        pk=challenge.pk,
        code_hash=challenge.code_hash,
        attempts=challenge.attempts,
        used_at__isnull=True,
        expires_at__gt=now,
        user__is_active=True,
        user__role__in=ADMIN_ROLES,
    )
    if not check_password(code, challenge.code_hash):
        if eligible_challenge.update(attempts=F("attempts") + 1) == 1:
            return None
        raise OTPChallengeError

    if eligible_challenge.update(used_at=now) != 1:
        raise OTPChallengeError
    return challenge.user
