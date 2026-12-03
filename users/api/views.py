import logging
from smtplib import SMTPException
from django.db import OperationalError

from rest_framework.authentication import TokenAuthentication
from rest_framework import generics, serializers, status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from users.models import EmailLoginOTP, User, UserManagementAuditLog
from vendors.tenancy import ensure_user_matches_request_vendor
from .otp import (
    OTPChallengeError,
    OTPDeliveryError,
    OTPResendCooldown,
    issue_email_otp,
    resend_email_otp,
    verify_email_otp,
)
from .permissions import IsActiveUser, IsRider, IsSuperAdmin, vendor_id_for_user
from .serializers import (
    LoginSerializer,
    ManagedUserSerializer,
    RiderActivationSerializer,
    RiderCreateSerializer,
)
from .throttles import (
    LoginIdentityThrottle,
    LoginIPThrottle,
    OTPResendIdentityThrottle,
    OTPResendIPThrottle,
    OTPVerificationIdentityThrottle,
    OTPVerificationIPThrottle,
)

logger = logging.getLogger(__name__)


class OTPChallengeSerializer(serializers.Serializer):
    challenge_id = serializers.UUIDField()


class OTPVerificationSerializer(OTPChallengeSerializer):
    otp = serializers.RegexField(
        regex=r"\A[0-9]{6}\Z",
        min_length=6,
        max_length=6,
        trim_whitespace=False,
        write_only=True,
    )


def _login_user_data(user):
    vendor_id = user.vendor_id
    vendor = user.vendor
    if user.role == User.Role.VENDOR_ADMIN and vendor is None:
        vendor = user.administered_vendors.first()
        vendor_id = vendor.pk if vendor else None
    return {
        "id": str(user.id),
        "phone_number": user.phone_number,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "role": user.role,
        "vendor": (
            {"id": str(vendor_id), "business_name": vendor.business_name}
            if vendor_id and vendor else None
        ),
    }


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [
        LoginIPThrottle,
        LoginIdentityThrottle,
    ]

    def post(self, request):
        serializer = LoginSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        if serializer.validated_data.get("otp_required"):
            try:
                challenge = issue_email_otp(user)
            except OTPChallengeError:
                return Response(
                    {"detail": "Invalid credentials."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            except OperationalError:
                logger.exception("Could not persist admin login OTP state.")
                return Response(
                    {"detail": "Unable to start verification. Try again later."},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            except (OTPDeliveryError, OSError, SMTPException):
                logger.exception("Could not send admin login OTP.")
                return Response(
                    {"detail": "Unable to send a verification code. Try again later."},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            return Response(
                {
                    "message": "A verification code has been sent to your email.",
                    "otp_required": True,
                    "challenge_id": str(challenge.challenge_id),
                },
                status=status.HTTP_200_OK,
            )

        token, _ = Token.objects.get_or_create(user=user)

        return Response(
            {
                "token": token.key,
                "user": _login_user_data(user),
            },
            status=status.HTTP_200_OK,
        )


class OTPVerificationView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [
        OTPVerificationIPThrottle,
        OTPVerificationIdentityThrottle,
    ]

    def post(self, request):
        serializer = OTPVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        challenge = EmailLoginOTP.objects.select_related("user").filter(
            challenge_id=serializer.validated_data["challenge_id"]
        ).first()
        if challenge is not None:
            ensure_user_matches_request_vendor(request, challenge.user)
        try:
            user = verify_email_otp(
                serializer.validated_data["challenge_id"],
                serializer.validated_data["otp"],
            )
        except OTPChallengeError:
            return Response(
                {"detail": "Invalid or expired verification code."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if user is None:
            return Response(
                {"detail": "Invalid or expired verification code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        token, _ = Token.objects.get_or_create(user=user)
        return Response(
            {"token": token.key, "user": _login_user_data(user)},
            status=status.HTTP_200_OK,
        )


class OTPResendView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [
        OTPResendIPThrottle,
        OTPResendIdentityThrottle,
    ]

    def post(self, request):
        serializer = OTPChallengeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        challenge = EmailLoginOTP.objects.select_related("user").filter(
            challenge_id=serializer.validated_data["challenge_id"]
        ).first()
        if challenge is not None:
            ensure_user_matches_request_vendor(request, challenge.user)
        try:
            resend_email_otp(serializer.validated_data["challenge_id"])
        except OTPResendCooldown:
            return Response(
                {"detail": "Please wait before requesting another verification code."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        except OTPChallengeError:
            return Response(
                {"detail": "Unable to resend verification code. Start login again."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except OperationalError:
            logger.exception("Could not persist admin OTP resend state.")
            return Response(
                {"detail": "Unable to resend verification code. Try again later."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except (OTPDeliveryError, OSError, SMTPException):
            logger.exception("Could not resend admin login OTP.")
            return Response(
                {"detail": "Unable to send a verification code. Try again later."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(
            {"message": "A new verification code has been sent to your email."},
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated, IsActiveUser]

    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get(self, request):
        return Response(_login_user_data(request.user))


class RiderProfileView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser, IsRider]

    def get(self, request):
        from orders.models import Order

        rider = request.user
        assigned_orders = Order.objects.filter(rider=rider).select_related(
            "vendor",
            "branch",
        )
        return Response({
            **_login_user_data(rider),
            "is_active": rider.is_active,
            "is_available": rider.is_available,
            "assigned_vendors": list(
                assigned_orders.order_by("vendor__business_name")
                .values_list("vendor__business_name", flat=True)
                .distinct()
            ),
            "assigned_branches": list(
                assigned_orders.filter(branch__isnull=False)
                .order_by("branch__name")
                .values_list("branch__name", flat=True)
                .distinct()
            ),
        })


class RiderAvailabilitySerializer(serializers.Serializer):
    is_available = serializers.BooleanField()


class RiderAvailabilityView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser, IsRider]

    def patch(self, request):
        serializer = RiderAvailabilitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request.user.is_available = serializer.validated_data["is_available"]
        request.user.save(update_fields=("is_available",))
        return Response({"is_available": request.user.is_available})


class UserManagementAuditLogView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser, IsSuperAdmin]

    def get(self, request):
        queryset = UserManagementAuditLog.objects.select_related("actor", "affected_user").all()
        return Response([
            {
                "id": str(entry.pk),
                "actor": (
                    f"{entry.actor.first_name} {entry.actor.last_name}".strip()
                    if entry.actor else None
                ),
                "affected_user": (
                    f"{entry.affected_user.first_name} {entry.affected_user.last_name}".strip()
                    if entry.affected_user else None
                ),
                "action": entry.action,
                "previous_values": entry.previous_values,
                "new_values": entry.new_values,
                "created_at": entry.created_at,
            }
            for entry in queryset[:500]
        ])


class ManagedUserQuerysetMixin:
    def get_queryset(self):
        user = self.request.user
        if user.role == User.Role.SUPER_ADMIN:
            return User.objects.exclude(role=User.Role.RIDER)
        if user.role == User.Role.VENDOR_ADMIN:
            vendor_id = vendor_id_for_user(user)
            if vendor_id:
                from django.db.models import Q

                return User.objects.filter(
                    Q(vendor_id=vendor_id) | Q(administered_vendors__pk=vendor_id),
                    role__in=(User.Role.VENDOR_ADMIN, User.Role.DISPATCHER),
                ).distinct()
        return User.objects.none()

    def check_manager_role(self):
        if self.request.user.role not in (
            User.Role.SUPER_ADMIN,
            User.Role.VENDOR_ADMIN,
        ):
            raise PermissionDenied("Your account cannot manage vendor users.")


class ManagedUserListCreateView(
    ManagedUserQuerysetMixin,
    generics.ListCreateAPIView,
):
    serializer_class = ManagedUserSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.check_manager_role()


class ManagedUserDetailView(
    ManagedUserQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    serializer_class = ManagedUserSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]
    http_method_names = ("get", "put", "patch", "head", "options")

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.check_manager_role()


class RiderListCreateView(generics.ListCreateAPIView):
    serializer_class = RiderCreateSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.user.role != User.Role.SUPER_ADMIN:
            raise PermissionDenied("Only Super Admins can manage riders.")

    def get_queryset(self):
        return User.objects.filter(role=User.Role.RIDER)

    def perform_create(self, serializer):
        serializer.save(role=User.Role.RIDER, vendor=None)


class RiderDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = RiderActivationSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]
    http_method_names = ("get", "patch", "head", "options")

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.user.role != User.Role.SUPER_ADMIN:
            raise PermissionDenied("Only Super Admins can manage riders.")

    def get_queryset(self):
        return User.objects.filter(role=User.Role.RIDER)
