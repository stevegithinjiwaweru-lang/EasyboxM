from django.urls import path
from .views import (
    LoginView,
    MeView,
    ManagedUserListCreateView,
    ManagedUserDetailView,
    RiderListCreateView,
    RiderDetailView,
)

urlpatterns = [
    path("login/", LoginView.as_view(), name="api_login"),
    path("me/", MeView.as_view(), name="api_me"),
    path("users/", ManagedUserListCreateView.as_view(), name="managed-user-list"),
    path(
        "users/<uuid:pk>/",
        ManagedUserDetailView.as_view(),
        name="managed-user-detail",
    ),
    path("riders/", RiderListCreateView.as_view(), name="rider-list"),
    path("riders/<uuid:pk>/", RiderDetailView.as_view(), name="rider-detail"),
]
