from django.urls import path
from .views import (
    OrderCancellationView,
    OrderDetailView,
    OrderActivityView,
    OrderFulfilmentView,
    OrderListCreateView,
    RiderDeliveryHistoryView,
    RiderDeliveryUpdateView,
    RiderDeliveryRecordView,
    RiderDeliveryPhotoView,
    ManagementSummaryView,
    RiderAssignmentView,
    OrderAuditLogView,
    RiderPerformanceView,
    ReportExportView,
    VendorDashboardSummaryView,
)

urlpatterns = [
    path("", OrderListCreateView.as_view(), name="order-list-create"),
    path(
        "management-summary/",
        ManagementSummaryView.as_view(),
        name="management-summary",
    ),
    path(
        "vendor-summary/",
        VendorDashboardSummaryView.as_view(),
        name="vendor-management-summary",
    ),
    path("audit-logs/", OrderAuditLogView.as_view(), name="order-audit-logs"),
    path("rider-performance/", RiderPerformanceView.as_view(), name="rider-performance"),
    path("report-export/", ReportExportView.as_view(), name="report-export"),
    path(
        "rider-history/",
        RiderDeliveryHistoryView.as_view(),
        name="rider-delivery-history",
    ),
    path(
        "<uuid:pk>/delivery-record/",
        RiderDeliveryRecordView.as_view(),
        name="rider-delivery-record",
    ),
    path(
        "<uuid:pk>/delivery-record/photo/",
        RiderDeliveryPhotoView.as_view(),
        name="rider-delivery-photo",
    ),
    path("<uuid:pk>/activity/", OrderActivityView.as_view(), name="order-activity"),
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
