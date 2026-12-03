import uuid

from django.conf import settings
from django.db import models


def default_vendor_payment_methods():
    return ["COD", "MPESA"]


class Vendor(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        INACTIVE = "INACTIVE", "Inactive"
        ARCHIVED = "ARCHIVED", "Archived"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    business_name = models.CharField(max_length=255, unique=True)
    hostname = models.CharField(max_length=253, unique=True, blank=True, null=True)
    logo = models.ImageField(
        upload_to="vendors/logos/",
        blank=True,
        null=True
    )

    contact_person = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    physical_address = models.TextField(blank=True)
    operating_areas = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )

    vendor_admin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="administered_vendors"
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_vendors"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["business_name"]

    def __str__(self):
        return self.business_name


class VendorBranch(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.CASCADE,
        related_name="branches",
    )
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=50)
    physical_location = models.TextField()
    contact_person = models.CharField(max_length=150, blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    contact_email = models.EmailField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=("vendor", "code"),
                name="unique_branch_code_per_vendor",
            ),
        ]

    def __str__(self):
        return f"{self.vendor.business_name} — {self.name}"


class BranchDispatcherAssignment(models.Model):
    """Current and historical assignment of a dispatcher to a vendor branch."""

    branch = models.ForeignKey(
        VendorBranch,
        on_delete=models.CASCADE,
        related_name="dispatcher_assignments",
    )
    dispatcher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="branch_assignments",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_branch_assignments",
    )
    assigned_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="revoked_branch_assignments",
    )
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("dispatcher__last_name", "dispatcher__first_name")
        constraints = [
            models.UniqueConstraint(
                fields=("branch", "dispatcher"),
                name="unique_dispatcher_assignment_per_branch",
            ),
        ]
        indexes = [
            models.Index(fields=("branch", "is_active"), name="branch_assignment_active_idx"),
            models.Index(fields=("dispatcher", "is_active"), name="dispatcher_assign_active_idx"),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError
        from users.models import User

        if not self.is_active:
            return
        if self.dispatcher_id and self.dispatcher.role != User.Role.DISPATCHER:
            raise ValidationError({"dispatcher": "Only Dispatcher accounts can be assigned."})
        if self.dispatcher_id and not self.dispatcher.is_active:
            raise ValidationError({"dispatcher": "The Dispatcher account must be active."})
        if self.branch_id and self.branch.status != VendorBranch.Status.ACTIVE:
            raise ValidationError({"branch": "Dispatchers can only be assigned to active branches."})
        if self.branch_id and self.dispatcher_id and self.branch.vendor_id != self.dispatcher.vendor_id:
            raise ValidationError({"dispatcher": "The Dispatcher must belong to the branch vendor."})


class BranchOperatingSchedule(models.Model):
    branch = models.ForeignKey(
        VendorBranch,
        on_delete=models.CASCADE,
        related_name="operating_schedules",
    )
    weekday = models.PositiveSmallIntegerField()
    opening_time = models.TimeField(null=True, blank=True)
    closing_time = models.TimeField(null=True, blank=True)
    is_closed = models.BooleanField(default=False)

    class Meta:
        ordering = ["weekday"]
        constraints = [
            models.UniqueConstraint(
                fields=("branch", "weekday"),
                name="unique_branch_schedule_weekday",
            ),
            models.CheckConstraint(
                check=models.Q(weekday__gte=0, weekday__lte=6),
                name="branch_schedule_weekday_0_to_6",
            ),
        ]


class BranchTemporaryClosure(models.Model):
    branch = models.ForeignKey(
        VendorBranch,
        on_delete=models.CASCADE,
        related_name="temporary_closures",
    )
    closure_date = models.DateField()
    reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["closure_date"]
        constraints = [
            models.UniqueConstraint(
                fields=("branch", "closure_date"),
                name="unique_branch_temporary_closure_date",
            ),
        ]


class DeliveryServiceArea(models.Model):
    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.CASCADE,
        related_name="delivery_service_areas",
    )
    branch = models.ForeignKey(
        VendorBranch,
        on_delete=models.CASCADE,
        related_name="delivery_service_areas",
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    coverage = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=("vendor", "name"),
                name="unique_service_area_name_per_vendor",
            ),
        ]


class VendorOperationalSettings(models.Model):
    class OrderSource(models.TextChoices):
        MANUAL = "MANUAL", "Manual"
        SHOPIFY = "SHOPIFY", "Shopify"
        CSV = "CSV", "CSV"
        API = "API", "API"

    class OrderManagement(models.TextChoices):
        EXTERNAL = "EXTERNAL", "External"
        EASYBOX = "EASYBOX", "Easybox"
        HYBRID = "HYBRID", "Hybrid"

    class RiderManagement(models.TextChoices):
        EASYBOX = "EASYBOX", "Easybox"
        VENDOR = "VENDOR", "Vendor"
        BOTH = "BOTH", "Both"

    class DispatchManagement(models.TextChoices):
        VENDOR = "VENDOR", "Vendor"
        EASYBOX = "EASYBOX", "Easybox"

    class DeliveryUpdates(models.TextChoices):
        RIDER_APP = "RIDER_APP", "Rider App"
        CSV = "CSV", "CSV"
        API = "API", "API"

    vendor = models.OneToOneField(
        Vendor,
        on_delete=models.CASCADE,
        related_name="operational_settings",
    )
    order_source = models.CharField(
        max_length=20, choices=OrderSource.choices, default=OrderSource.MANUAL
    )
    order_management = models.CharField(
        max_length=20, choices=OrderManagement.choices, default=OrderManagement.EASYBOX
    )
    rider_management = models.CharField(
        max_length=20, choices=RiderManagement.choices, default=RiderManagement.EASYBOX
    )
    dispatch_management = models.CharField(
        max_length=20, choices=DispatchManagement.choices, default=DispatchManagement.EASYBOX
    )
    delivery_updates = models.CharField(
        max_length=20, choices=DeliveryUpdates.choices, default=DeliveryUpdates.RIDER_APP
    )
    payment_methods = models.JSONField(default=default_vendor_payment_methods)
    otp_authentication_enabled = models.BooleanField(default=True)
    vendor_portal_enabled = models.BooleanField(default=True)
    accepting_orders = models.BooleanField(default=True)
    temporary_suspension_until = models.DateTimeField(null=True, blank=True)
    permitted_order_sources = models.JSONField(
        default=list,
        blank=True,
    )
    fulfilment_notes = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class VendorIntegrationConfig(models.Model):
    class Provider(models.TextChoices):
        SHOPIFY = "SHOPIFY", "Shopify"
        OTHER = "OTHER", "Other"

    class SyncStatus(models.TextChoices):
        NOT_CONFIGURED = "NOT_CONFIGURED", "Not configured"
        PENDING = "PENDING", "Pending"
        ACTIVE = "ACTIVE", "Active"
        ERROR = "ERROR", "Error"
        DISABLED = "DISABLED", "Disabled"

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.CASCADE,
        related_name="integration_configs",
    )
    provider = models.CharField(max_length=30, choices=Provider.choices)
    store_identifier = models.CharField(max_length=255, blank=True)
    secret_reference = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=False)
    sync_status = models.CharField(
        max_length=30,
        choices=SyncStatus.choices,
        default=SyncStatus.NOT_CONFIGURED,
    )
    last_synced_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("vendor", "provider"),
                name="unique_integration_provider_per_vendor",
            ),
        ]


class VendorNotificationPreferences(models.Model):
    vendor = models.OneToOneField(
        Vendor,
        on_delete=models.CASCADE,
        related_name="notification_preferences",
    )
    new_orders = models.BooleanField(default=True)
    order_cancellations = models.BooleanField(default=True)
    order_fulfilment = models.BooleanField(default=True)
    failed_delivery = models.BooleanField(default=True)
    delivery_completion = models.BooleanField(default=True)
    operational_alerts = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)


class VendorConfigurationAuditLog(models.Model):
    class Category(models.TextChoices):
        PROFILE = "PROFILE", "Profile"
        HOSTNAME = "HOSTNAME", "Hostname"
        BRANCH = "BRANCH", "Branch"
        DISPATCHER_ASSIGNMENT = "DISPATCHER_ASSIGNMENT", "Dispatcher assignment"
        SCHEDULE = "SCHEDULE", "Schedule"
        SERVICE_AREA = "SERVICE_AREA", "Service area"
        ORDER_SETTINGS = "ORDER_SETTINGS", "Order settings"
        INTEGRATION = "INTEGRATION", "Integration"
        NOTIFICATIONS = "NOTIFICATIONS", "Notifications"

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.PROTECT,
        related_name="configuration_audit_logs",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="vendor_configuration_actions",
    )
    category = models.CharField(max_length=30, choices=Category.choices)
    record_type = models.CharField(max_length=100)
    record_id = models.CharField(max_length=100, blank=True)
    previous_values = models.JSONField(default=dict, blank=True)
    new_values = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


def record_vendor_configuration_audit(
    *,
    vendor,
    actor,
    category,
    record_type,
    record_id="",
    previous_values=None,
    new_values=None,
):
    return VendorConfigurationAuditLog.objects.create(
        vendor=vendor,
        actor=actor,
        category=category,
        record_type=record_type,
        record_id=str(record_id),
        previous_values=previous_values or {},
        new_values=new_values or {},
    )
