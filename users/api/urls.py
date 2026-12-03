from django.urls import path
from .views import (
    LoginView,
    LogoutView,
    MeView,
    ManagedUserListCreateView,
    ManagedUserDetailView,
    OTPResendView,
    OTPVerificationView,
    RiderListCreateView,
    RiderDetailView,
    RiderAvailabilityView,
    RiderProfileView,
    UserManagementAuditLogView,
)

urlpatterns = [
    path("login/", LoginView.as_view(), name="api_login"),
    path("logout/", LogoutView.as_view(), name="api_logout"),
    path("verify-otp/", OTPVerificationView.as_view(), name="api_verify_otp"),
    path("resend-otp/", OTPResendView.as_view(), name="api_resend_otp"),
    path("me/", MeView.as_view(), name="api_me"),
    path("users/", ManagedUserListCreateView.as_view(), name="managed-user-list"),
    path(
        "users/<uuid:pk>/",
        ManagedUserDetailView.as_view(),
        name="managed-user-detail",
    ),
    path("riders/", RiderListCreateView.as_view(), name="rider-list"),
    path("riders/<uuid:pk>/", RiderDetailView.as_view(), name="rider-detail"),
    path("rider/profile/", RiderProfileView.as_view(), name="rider-profile"),
    path(
        "rider/availability/",
        RiderAvailabilityView.as_view(),
        name="rider-availability",
    ),
    path("audit-logs/", UserManagementAuditLogView.as_view(), name="user-management-audit-logs"),
]
