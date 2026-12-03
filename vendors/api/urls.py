from django.urls import path
from .views import (
    VendorBranchDetailView,
    VendorBranchListCreateView,
    BranchClosureDetailView,
    BranchClosureListCreateView,
    BranchScheduleDetailView,
    BranchScheduleListCreateView,
    VendorBrandingView,
    VendorConfigurationAuditListView,
    VendorConfigurationView,
    VendorDetailView,
    VendorIntegrationDetailView,
    VendorIntegrationListCreateView,
    AssignedBranchListView,
    BranchDispatcherDetailView,
    BranchDispatcherListCreateView,
    VendorListCreateView,
    VendorServiceAreaListCreateView,
    VendorServiceAreaDetailView,
)

urlpatterns = [
    path("assigned-branches/", AssignedBranchListView.as_view(), name="assigned-branches"),
    path("resolve-host/", VendorBrandingView.as_view(), name="vendor-branding"),
    path("configuration/", VendorConfigurationView.as_view(), name="vendor-configuration"),
    path("configuration/branches/", VendorBranchListCreateView.as_view(), name="vendor-branches"),
    path(
        "configuration/branches/<uuid:branch_id>/dispatchers/",
        BranchDispatcherListCreateView.as_view(),
        name="branch-dispatchers",
    ),
    path(
        "configuration/branches/<uuid:branch_id>/dispatchers/<int:assignment_id>/",
        BranchDispatcherDetailView.as_view(),
        name="branch-dispatcher-detail",
    ),
    path(
        "configuration/branches/<uuid:pk>/",
        VendorBranchDetailView.as_view(),
        name="vendor-branch-detail",
    ),
    path(
        "configuration/branches/<uuid:branch_id>/schedules/",
        BranchScheduleListCreateView.as_view(),
        name="branch-schedules",
    ),
    path(
        "configuration/branches/<uuid:branch_id>/schedules/<int:pk>/",
        BranchScheduleDetailView.as_view(),
        name="branch-schedule-detail",
    ),
    path(
        "configuration/branches/<uuid:branch_id>/closures/",
        BranchClosureListCreateView.as_view(),
        name="branch-closures",
    ),
    path(
        "configuration/branches/<uuid:branch_id>/closures/<int:pk>/",
        BranchClosureDetailView.as_view(),
        name="branch-closure-detail",
    ),
    path(
        "configuration/service-areas/",
        VendorServiceAreaListCreateView.as_view(),
        name="vendor-service-areas",
    ),
    path(
        "configuration/service-areas/<int:pk>/",
        VendorServiceAreaDetailView.as_view(),
        name="vendor-service-area-detail",
    ),
    path(
        "configuration/integrations/",
        VendorIntegrationListCreateView.as_view(),
        name="vendor-integrations",
    ),
    path(
        "configuration/integrations/<int:pk>/",
        VendorIntegrationDetailView.as_view(),
        name="vendor-integration-detail",
    ),
    path(
        "configuration/audit/",
        VendorConfigurationAuditListView.as_view(),
        name="vendor-configuration-audit",
    ),
    path("", VendorListCreateView.as_view(), name="vendor-list-create"),
    path("<uuid:pk>/", VendorDetailView.as_view(), name="vendor-detail"),
]
