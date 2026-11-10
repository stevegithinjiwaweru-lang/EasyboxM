from django.urls import path
from .views import (
    OrderCancellationView,
    OrderDetailView,
    OrderFulfilmentView,
    OrderListCreateView,
    RiderDeliveryHistoryView,
    RiderDeliveryUpdateView,
    RiderAssignmentView,
)

urlpatterns = [
    path("", OrderListCreateView.as_view(), name="order-list-create"),
    path(
        "rider-history/",
        RiderDeliveryHistoryView.as_view(),
        name="rider-delivery-history",
    ),
    path(
        "<uuid:pk>/cancel/",
        OrderCancellationView.as_view(),
        name="order-cancel",
    ),
    path(
        "<uuid:pk>/send-for-fulfilment/",
        OrderFulfilmentView.as_view(),
        name="order-send-for-fulfilment",
    ),
    path(
        "<uuid:pk>/assign-rider/",
        RiderAssignmentView.as_view(),
        name="order-assign-rider",
    ),
    path(
        "<uuid:pk>/delivery-update/",
        RiderDeliveryUpdateView.as_view(),
        name="rider-delivery-update",
    ),
    path("<uuid:pk>/", OrderDetailView.as_view(), name="order-detail"),
]
