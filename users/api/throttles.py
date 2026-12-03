import hashlib

from rest_framework.throttling import SimpleRateThrottle

from users.models import EmailLoginOTP


class AuthenticationThrottle(SimpleRateThrottle):
    def cache_key(self, identity):
        digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": digest}

    def get_cache_key(self, request, view):
        raise NotImplementedError


class AuthenticationIPThrottle(AuthenticationThrottle):
    def get_cache_key(self, request, view):
        return self.cache_key(self.get_ident(request))


class AuthenticationIdentityThrottle(AuthenticationThrottle):
    def get_identity(self, request):
        email = request.data.get("email")
        phone_number = request.data.get("phone_number")
        if isinstance(email, str) and email:
            return f"email:{email.strip().casefold()}"
        if isinstance(phone_number, str) and phone_number:
            return f"phone:{phone_number.strip()}"

        challenge_id = request.data.get("challenge_id")
        if isinstance(challenge_id, str) and challenge_id:
            user_id = (
                EmailLoginOTP.objects.filter(challenge_id=challenge_id)
                .values_list("user_id", flat=True)
                .first()
            )
            if user_id is not None:
                return f"user:{user_id}"
            return f"challenge:{challenge_id}"
        return None

    def get_cache_key(self, request, view):
        identity = self.get_identity(request)
        if identity is None:
            return None
        return self.cache_key(identity)


class LoginIPThrottle(AuthenticationIPThrottle):
    scope = "auth_login_ip"


class LoginIdentityThrottle(AuthenticationIdentityThrottle):
    scope = "auth_login_identity"


class OTPVerificationIPThrottle(AuthenticationIPThrottle):
    scope = "auth_otp_verify_ip"


class OTPVerificationIdentityThrottle(AuthenticationIdentityThrottle):
    scope = "auth_otp_verify_identity"


class OTPResendIPThrottle(AuthenticationIPThrottle):
    scope = "auth_otp_resend_ip"


class OTPResendIdentityThrottle(AuthenticationIdentityThrottle):
    scope = "auth_otp_resend_identity"
