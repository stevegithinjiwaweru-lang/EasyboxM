import json

from django.db import transaction
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    BranchDispatcherAssignmentSerializer,
    DispatcherAssignmentCreateSerializer,
    BranchOperatingScheduleSerializer,
    BranchTemporaryClosureSerializer,
    DeliveryServiceAreaSerializer,
    VendorBranchSerializer,
    VendorConfigurationAuditLogSerializer,
    VendorIntegrationConfigSerializer,
    VendorNotificationPreferencesSerializer,
    VendorOperationalSettingsSerializer,
    VendorSerializer,
)
from vendors.models import (
    BranchDispatcherAssignment,
    BranchOperatingSchedule,
    BranchTemporaryClosure,
    DeliveryServiceArea,
    Vendor,
    VendorBranch,
    VendorConfigurationAuditLog,
    VendorIntegrationConfig,
    VendorNotificationPreferences,
    VendorOperationalSettings,
    record_vendor_configuration_audit,
)
from vendors.branch_assignments import (
    active_dispatcher_count,
    assign_dispatcher,
    revoke_dispatcher_assignment,
)
from vendors.tenancy import vendor_for_request
from users.api.permissions import IsActiveUser, vendor_id_for_user


class VendorBrandingView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        vendor = vendor_for_request(request)
        if vendor is None:
            raise PermissionDenied("A vendor hostname is required.")
        return Response({
            "id": str(vendor.pk),
            "business_name": vendor.business_name,
            "hostname": vendor.hostname,
            "logo": (
                request.build_absolute_uri(vendor.logo.url)
                if vendor.logo else None
            ),
            "status": vendor.status,
            "vendor_portal_enabled": (
                getattr(vendor, "operational_settings", None).vendor_portal_enabled
                if hasattr(vendor, "operational_settings") else True
            ),
        })


class VendorListCreateView(generics.ListCreateAPIView):
    serializer_class = VendorSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get_queryset(self):
        user = self.request.user

        if user.role == "SUPER_ADMIN":
            return Vendor.objects.all()

        vendor_id = vendor_id_for_user(user)
        return Vendor.objects.filter(pk=vendor_id) if vendor_id else Vendor.objects.none()

    def perform_create(self, serializer):
        if self.request.user.role != "SUPER_ADMIN":
            raise PermissionDenied("Only Super Admins can create vendors.")

        serializer.save(created_by=self.request.user)


class VendorDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = VendorSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]
    http_method_names = ("get", "put", "patch", "head", "options")

    def get_queryset(self):
        user = self.request.user

        if user.role == "SUPER_ADMIN":
            return Vendor.objects.all()

        vendor_id = vendor_id_for_user(user)
        return Vendor.objects.filter(pk=vendor_id) if vendor_id else Vendor.objects.none()

    def update(self, request, *args, **kwargs):
        if request.user.role != "SUPER_ADMIN":
            raise PermissionDenied("Only Super Admins can modify vendors.")
        if request.data.get("status") == Vendor.Status.ACTIVE:
            vendor = self.get_object()
            operational, _ = VendorOperationalSettings.objects.get_or_create(vendor=vendor)
            validator = VendorOperationalSettingsSerializer(operational)
            checked = VendorOperationalSettingsSerializer(data=validator.data)
            checked.is_valid(raise_exception=True)
        return super().update(request, *args, **kwargs)


class VendorConfigurationMixin:
    def get_vendor(self):
        user = self.request.user

        if user.role not in ("SUPER_ADMIN", "VENDOR_ADMIN"):
            raise PermissionDenied("This workspace is not available to your role.")

        if user.role == "SUPER_ADMIN":
            vendor_id = self.request.query_params.get("vendor_id")
            if not vendor_id:
                raise PermissionDenied(
                    "vendor_id is required for Super Admin configuration access."
                )
            return get_object_or_404(Vendor, pk=vendor_id)

        vendor_id = vendor_id_for_user(user)
        if not vendor_id:
            raise PermissionDenied("An active vendor assignment is required.")

        return get_object_or_404(Vendor, pk=vendor_id)

    def require_configuration_admin(self):
        user = self.request.user

        if user.role not in ("SUPER_ADMIN", "VENDOR_ADMIN"):
            raise PermissionDenied(
                "Only vendor administrators can manage configuration."
            )

        self.get_vendor()


class VendorConfigurationView(VendorConfigurationMixin, APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get(self, request):
        vendor = self.get_vendor()
        operational, _ = VendorOperationalSettings.objects.get_or_create(vendor=vendor)
        notifications, _ = VendorNotificationPreferences.objects.get_or_create(vendor=vendor)
        return Response({
            "vendor": VendorSerializer(vendor, context={"request": request}).data,
            "operational_settings": VendorOperationalSettingsSerializer(operational).data,
            "notification_preferences": VendorNotificationPreferencesSerializer(notifications).data,
            "branches": VendorBranchSerializer(
                vendor.branches.all(), many=True, context={"request": request}
            ).data,
            "service_areas": DeliveryServiceAreaSerializer(
                vendor.delivery_service_areas.all(), many=True, context={"vendor": vendor}
            ).data,
            "integrations": VendorIntegrationConfigSerializer(
                vendor.integration_configs.all(), many=True
            ).data,
        })

    @transaction.atomic
    def patch(self, request):
        vendor = self.get_vendor()
        if request.user.role not in ("SUPER_ADMIN", "VENDOR_ADMIN"):
            raise PermissionDenied("Only vendor administrators can update configuration.")

        operational_data = request.data.get("operational_settings")
        managed_keys = {
            "order_source", "order_management", "rider_management",
            "dispatch_management", "delivery_updates", "payment_methods",
            "otp_authentication_enabled", "vendor_portal_enabled",
        }
        if (
            operational_data is not None
            and request.user.role != "SUPER_ADMIN"
            and managed_keys.intersection(operational_data.keys())
        ):
            raise PermissionDenied("Only Super Admins can manage vendor configuration options.")
        notification_data = request.data.get("notification_preferences")
        if operational_data is not None:
            operational, _ = VendorOperationalSettings.objects.get_or_create(vendor=vendor)
            serializer = VendorOperationalSettingsSerializer(
                operational, data=operational_data, partial=True
            )
            serializer.is_valid(raise_exception=True)
            previous = VendorOperationalSettingsSerializer(operational).data
            serializer.save()
            record_vendor_configuration_audit(
                vendor=vendor, actor=request.user,
                category=VendorConfigurationAuditLog.Category.ORDER_SETTINGS,
                record_type="VendorOperationalSettings",
                record_id=operational.pk,
                previous_values=previous,
                new_values=serializer.data,
            )
        if notification_data is not None:
            notifications, _ = VendorNotificationPreferences.objects.get_or_create(vendor=vendor)
            serializer = VendorNotificationPreferencesSerializer(
                notifications, data=notification_data, partial=True
            )
            serializer.is_valid(raise_exception=True)
            previous = VendorNotificationPreferencesSerializer(notifications).data
            serializer.save()
            record_vendor_configuration_audit(
                vendor=vendor, actor=request.user,
                category=VendorConfigurationAuditLog.Category.NOTIFICATIONS,
                record_type="VendorNotificationPreferences",
                record_id=notifications.pk,
                previous_values=previous,
                new_values=serializer.data,
            )
        return self.get(request)


class VendorBranchListCreateView(VendorConfigurationMixin, generics.ListCreateAPIView):
    serializer_class = VendorBranchSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.method == "POST" and request.user.role not in ("VENDOR_ADMIN", "SUPER_ADMIN"):
            raise PermissionDenied("Only vendor administrators and Super Admins can create branches.")

    def get_queryset(self):
        return VendorBranch.objects.filter(vendor=self.get_vendor())

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["vendor"] = self.get_vendor()
        return context

    def perform_create(self, serializer):
        vendor = self.get_vendor()
        try:
            with transaction.atomic():
                Vendor.objects.select_for_update().get(pk=vendor.pk)
                branch = serializer.save(vendor=vendor)
                if branch.status == VendorBranch.Status.ACTIVE and not active_dispatcher_count(branch):
                    raise DjangoValidationError("An active branch must have an active assigned Dispatcher.")
        except DjangoValidationError as error:
            raise ValidationError(error.messages[0])
        record_vendor_configuration_audit(
            vendor=vendor, actor=self.request.user,
            category=VendorConfigurationAuditLog.Category.BRANCH,
            record_type="VendorBranch", record_id=branch.pk,
            new_values=json.loads(json.dumps(VendorBranchSerializer(branch).data, default=str)),
        )


class VendorBranchDetailView(VendorConfigurationMixin, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = VendorBranchSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get_queryset(self):
        return VendorBranch.objects.filter(vendor=self.get_vendor())

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["vendor"] = self.get_vendor()
        return context

    def perform_update(self, serializer):
        self.require_configuration_admin()
        with transaction.atomic():
            initial_dispatchers = serializer.validated_data.get("_initial_dispatchers", [])
            for dispatcher_id in sorted(user.pk for user in initial_dispatchers):
                from users.models import User
                User.objects.select_for_update().get(pk=dispatcher_id)
            branch = VendorBranch.objects.select_for_update().get(
                pk=self.get_object().pk,
                vendor=self.get_vendor(),
            )
            previous = json.loads(json.dumps(VendorBranchSerializer(branch).data, default=str))
            try:
                serializer.instance = branch
                branch = serializer.save()
            except DjangoValidationError as error:
                raise ValidationError(error.messages[0])
            if branch.status == VendorBranch.Status.ACTIVE and not active_dispatcher_count(branch):
                raise ValidationError("An active branch must have an active assigned Dispatcher.")
        record_vendor_configuration_audit(
            vendor=branch.vendor, actor=self.request.user,
            category=VendorConfigurationAuditLog.Category.BRANCH,
            record_type="VendorBranch", record_id=branch.pk,
            previous_values=previous,
            new_values=json.loads(json.dumps(VendorBranchSerializer(branch).data, default=str)),
        )

    @transaction.atomic
    def perform_destroy(self, instance):
        self.require_configuration_admin()
        instance = VendorBranch.objects.select_for_update().get(pk=instance.pk)
        if (
            BranchDispatcherAssignment.objects.filter(branch=instance).exists()
            or instance.orders.exists()
        ):
            raise ValidationError(
                "Branches with order or assignment history cannot be deleted. Suspend the branch instead."
            )
        vendor = instance.vendor
        record_vendor_configuration_audit(
            vendor=vendor, actor=self.request.user,
            category=VendorConfigurationAuditLog.Category.BRANCH,
            record_type="VendorBranch", record_id=instance.pk,
            previous_values=json.loads(json.dumps(VendorBranchSerializer(instance).data, default=str)),
        )
        instance.delete()


class AssignedBranchListView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get(self, request):
        if request.user.role != "DISPATCHER":
            raise PermissionDenied("Only Dispatchers can list their assigned branches.")
        vendor_id = vendor_id_for_user(request.user)
        branches = VendorBranch.objects.filter(
            vendor_id=vendor_id,
            status=VendorBranch.Status.ACTIVE,
            dispatcher_assignments__dispatcher=request.user,
            dispatcher_assignments__is_active=True,
        ).distinct().order_by("name")
        return Response(VendorBranchSerializer(branches, many=True).data)


class BranchDispatcherListCreateView(VendorConfigurationMixin, APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get_branch(self, branch_id):
        return get_object_or_404(
            VendorBranch.objects.select_related("vendor"),
            pk=branch_id,
            vendor=self.get_vendor(),
        )

    def get(self, request, branch_id):
        branch = self.get_branch(branch_id)
        assignments = BranchDispatcherAssignment.objects.filter(
            branch=branch,
        ).select_related("dispatcher", "assigned_by", "revoked_by")
        return Response(BranchDispatcherAssignmentSerializer(assignments, many=True).data)

    def post(self, request, branch_id):
        if request.user.role not in ("VENDOR_ADMIN", "SUPER_ADMIN"):
            raise PermissionDenied("Only vendor administrators and Super Admins can assign Dispatchers.")
        branch = self.get_branch(branch_id)
        serializer = DispatcherAssignmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            assignment = assign_dispatcher(
                branch_id=branch.pk,
                dispatcher_id=serializer.validated_data["dispatcher"].pk,
                actor=request.user,
            )
        except DjangoValidationError as error:
            raise ValidationError(error.messages[0])
        assignment = BranchDispatcherAssignment.objects.select_related(
            "dispatcher", "assigned_by", "revoked_by"
        ).get(pk=assignment.pk)
        return Response(BranchDispatcherAssignmentSerializer(assignment).data, status=201)


class BranchDispatcherDetailView(VendorConfigurationMixin, APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def delete(self, request, branch_id, assignment_id):
        if request.user.role not in ("VENDOR_ADMIN", "SUPER_ADMIN"):
            raise PermissionDenied("Only vendor administrators and Super Admins can remove Dispatcher assignments.")
        branch = get_object_or_404(
            VendorBranch,
            pk=branch_id,
            vendor=self.get_vendor(),
        )
        try:
            assignment = revoke_dispatcher_assignment(
                assignment_id=assignment_id,
                branch_id=branch.pk,
                actor=request.user,
            )
        except BranchDispatcherAssignment.DoesNotExist:
            get_object_or_404(
                BranchDispatcherAssignment,
                pk=assignment_id,
                branch=branch,
            )
        except DjangoValidationError as error:
            raise ValidationError(error.messages[0])
        return Response(BranchDispatcherAssignmentSerializer(assignment).data)


class BranchScheduleListCreateView(VendorConfigurationMixin, generics.ListCreateAPIView):
    serializer_class = BranchOperatingScheduleSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get_branch(self):
        return get_object_or_404(
            VendorBranch,
            pk=self.kwargs["branch_id"],
            vendor=self.get_vendor(),
        )

    def get_queryset(self):
        return BranchOperatingSchedule.objects.filter(branch=self.get_branch())

    def perform_create(self, serializer):
        self.require_configuration_admin()
        branch = self.get_branch()
        schedule = serializer.save(branch=branch)
        record_vendor_configuration_audit(
            vendor=branch.vendor, actor=self.request.user,
            category=VendorConfigurationAuditLog.Category.SCHEDULE,
            record_type="BranchOperatingSchedule", record_id=schedule.pk,
            new_values=BranchOperatingScheduleSerializer(schedule).data,
        )


class BranchScheduleDetailView(VendorConfigurationMixin, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = BranchOperatingScheduleSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get_queryset(self):
        return BranchOperatingSchedule.objects.filter(
            branch__pk=self.kwargs["branch_id"],
            branch__vendor=self.get_vendor(),
        )

    def perform_update(self, serializer):
        self.require_configuration_admin()
        schedule = self.get_object()
        previous = BranchOperatingScheduleSerializer(schedule).data
        schedule = serializer.save()
        record_vendor_configuration_audit(
            vendor=schedule.branch.vendor, actor=self.request.user,
            category=VendorConfigurationAuditLog.Category.SCHEDULE,
            record_type="BranchOperatingSchedule", record_id=schedule.pk,
            previous_values=previous,
            new_values=BranchOperatingScheduleSerializer(schedule).data,
        )

    def perform_destroy(self, instance):
        self.require_configuration_admin()
        vendor = instance.branch.vendor
        record_vendor_configuration_audit(
            vendor=vendor, actor=self.request.user,
            category=VendorConfigurationAuditLog.Category.SCHEDULE,
            record_type="BranchOperatingSchedule", record_id=instance.pk,
            previous_values=BranchOperatingScheduleSerializer(instance).data,
        )
        instance.delete()


class BranchClosureListCreateView(VendorConfigurationMixin, generics.ListCreateAPIView):
    serializer_class = BranchTemporaryClosureSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get_branch(self):
        return get_object_or_404(
            VendorBranch,
            pk=self.kwargs["branch_id"],
            vendor=self.get_vendor(),
        )

    def get_queryset(self):
        return BranchTemporaryClosure.objects.filter(branch=self.get_branch())

    def perform_create(self, serializer):
        self.require_configuration_admin()
        branch = self.get_branch()
        closure = serializer.save(branch=branch)
        record_vendor_configuration_audit(
            vendor=branch.vendor, actor=self.request.user,
            category=VendorConfigurationAuditLog.Category.SCHEDULE,
            record_type="BranchTemporaryClosure", record_id=closure.pk,
            new_values=BranchTemporaryClosureSerializer(closure).data,
        )


class BranchClosureDetailView(VendorConfigurationMixin, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = BranchTemporaryClosureSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get_queryset(self):
        return BranchTemporaryClosure.objects.filter(
            branch__pk=self.kwargs["branch_id"],
            branch__vendor=self.get_vendor(),
        )

    def perform_update(self, serializer):
        self.require_configuration_admin()
        closure = self.get_object()
        previous = BranchTemporaryClosureSerializer(closure).data
        closure = serializer.save()
        record_vendor_configuration_audit(
            vendor=closure.branch.vendor, actor=self.request.user,
            category=VendorConfigurationAuditLog.Category.SCHEDULE,
            record_type="BranchTemporaryClosure", record_id=closure.pk,
            previous_values=previous,
            new_values=BranchTemporaryClosureSerializer(closure).data,
        )

    def perform_destroy(self, instance):
        self.require_configuration_admin()
        vendor = instance.branch.vendor
        record_vendor_configuration_audit(
            vendor=vendor, actor=self.request.user,
            category=VendorConfigurationAuditLog.Category.SCHEDULE,
            record_type="BranchTemporaryClosure", record_id=instance.pk,
            previous_values=BranchTemporaryClosureSerializer(instance).data,
        )
        instance.delete()


class VendorServiceAreaListCreateView(VendorConfigurationMixin, generics.ListCreateAPIView):
    serializer_class = DeliveryServiceAreaSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get_queryset(self):
        return DeliveryServiceArea.objects.filter(vendor=self.get_vendor())

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "vendor": self.get_vendor()}

    def perform_create(self, serializer):
        self.require_configuration_admin()
        vendor = self.get_vendor()
        area = serializer.save(vendor=vendor)
        record_vendor_configuration_audit(
            vendor=vendor, actor=self.request.user,
            category=VendorConfigurationAuditLog.Category.SERVICE_AREA,
            record_type="DeliveryServiceArea", record_id=area.pk,
            new_values=DeliveryServiceAreaSerializer(area).data,
        )


class VendorServiceAreaDetailView(VendorConfigurationMixin, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = DeliveryServiceAreaSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get_queryset(self):
        return DeliveryServiceArea.objects.filter(vendor=self.get_vendor())

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "vendor": self.get_vendor()}

    def perform_update(self, serializer):
        self.require_configuration_admin()
        area = self.get_object()
        previous = DeliveryServiceAreaSerializer(area).data
        area = serializer.save()
        record_vendor_configuration_audit(
            vendor=area.vendor, actor=self.request.user,
            category=VendorConfigurationAuditLog.Category.SERVICE_AREA,
            record_type="DeliveryServiceArea", record_id=area.pk,
            previous_values=previous,
            new_values=DeliveryServiceAreaSerializer(area).data,
        )

    def perform_destroy(self, instance):
        self.require_configuration_admin()
        vendor = instance.vendor
        record_vendor_configuration_audit(
            vendor=vendor, actor=self.request.user,
            category=VendorConfigurationAuditLog.Category.SERVICE_AREA,
            record_type="DeliveryServiceArea", record_id=instance.pk,
            previous_values=DeliveryServiceAreaSerializer(instance).data,
        )
        instance.delete()


class VendorIntegrationListCreateView(
    VendorConfigurationMixin, generics.ListCreateAPIView
):
    serializer_class = VendorIntegrationConfigSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get_queryset(self):
        return VendorIntegrationConfig.objects.filter(vendor=self.get_vendor())

    def perform_create(self, serializer):
        vendor = self.get_vendor()
        if self.request.user.role != "SUPER_ADMIN":
            raise PermissionDenied("Only Super Admins can configure integrations.")
        integration = serializer.save(vendor=vendor)
        record_vendor_configuration_audit(
            vendor=vendor, actor=self.request.user,
            category=VendorConfigurationAuditLog.Category.INTEGRATION,
            record_type="VendorIntegrationConfig", record_id=integration.pk,
            new_values=VendorIntegrationConfigSerializer(integration).data,
        )


class VendorIntegrationDetailView(
    VendorConfigurationMixin, generics.RetrieveUpdateAPIView
):
    serializer_class = VendorIntegrationConfigSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get_queryset(self):
        return VendorIntegrationConfig.objects.filter(vendor=self.get_vendor())

    def perform_update(self, serializer):
        if self.request.user.role != "SUPER_ADMIN":
            raise PermissionDenied("Only Super Admins can configure integrations.")
        integration = self.get_object()
        previous = VendorIntegrationConfigSerializer(integration).data
        integration = serializer.save()
        record_vendor_configuration_audit(
            vendor=integration.vendor, actor=self.request.user,
            category=VendorConfigurationAuditLog.Category.INTEGRATION,
            record_type="VendorIntegrationConfig", record_id=integration.pk,
            previous_values=previous,
            new_values=VendorIntegrationConfigSerializer(integration).data,
        )


class VendorConfigurationAuditListView(VendorConfigurationMixin, generics.ListAPIView):
    serializer_class = VendorConfigurationAuditLogSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get_queryset(self):
        return VendorConfigurationAuditLog.objects.filter(
            vendor=self.get_vendor()
        ).select_related("actor")
