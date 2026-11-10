from rest_framework import generics, status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from users.models import User
from .permissions import IsActiveUser, vendor_id_for_user
from .serializers import (
    LoginSerializer,
    ManagedUserSerializer,
    RiderActivationSerializer,
    RiderCreateSerializer,
)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        token, _ = Token.objects.get_or_create(user=user)

        return Response(
            {
                "token": token.key,
                "user": {
                    "id": str(user.id),
                    "phone_number": user.phone_number,
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "role": user.role,
                },
            },
            status=status.HTTP_200_OK,
        )


class MeView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get(self, request):
        user = request.user
        return Response(
            {
                "id": str(user.id),
                "phone_number": user.phone_number,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "role": user.role,
            }
        )


class ManagedUserQuerysetMixin:
    def get_queryset(self):
        user = self.request.user
        if user.role == User.Role.SUPER_ADMIN:
            return User.objects.exclude(role=User.Role.RIDER)
        if user.role == User.Role.VENDOR_ADMIN:
            vendor_id = vendor_id_for_user(user)
            if vendor_id:
                return User.objects.filter(
                    vendor_id=vendor_id,
                    role=User.Role.DISPATCHER,
                )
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
