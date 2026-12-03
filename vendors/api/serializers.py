from rest_framework import serializers
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
import re
import json

from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError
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
from vendors.branch_assignments import active_dispatcher_count, assign_dispatcher
from users.models import (
    User,
    UserManagementAuditLog,
    record_user_management_audit,
)
from users.api.permissions import vendor_id_for_user


class VendorOperationalSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = VendorOperationalSettings
        fields = (
            "order_source", "order_management", "rider_management",
            "dispatch_management", "delivery_updates", "payment_methods",
            "otp_authentication_enabled", "vendor_portal_enabled",
            "accepting_orders", "temporary_suspension_until",
            "permitted_order_sources", "fulfilment_notes", "updated_at",
        )
        read_only_fields = ("updated_at",)

    def validate_payment_methods(self, value):
        allowed = {"COD", "MPESA"}
        if not isinstance(value, list) or not value:
            raise serializers.ValidationError("Select at least one payment method.")
        if any(not isinstance(item, str) or item not in allowed for item in value):
            raise serializers.ValidationError("Payment methods must be COD and/or MPESA.")
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Payment methods must be COD and/or MPESA.")
        return value


class VendorAdminAccountSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=201, trim_whitespace=True)
    email = serializers.EmailField()
    phone_number = serializers.CharField(max_length=20, trim_whitespace=True)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_phone_number(self, value):
        if User.objects.filter(phone_number=value).exists():
            raise serializers.ValidationError("An account already uses this phone number.")
        return value

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account already uses this email address.")
        return value

    def validate(self, attrs):
        parts = attrs["full_name"].split()
        if len(parts) < 2:
            raise serializers.ValidationError({
                "full_name": "Enter the administrator's first and last name."
            })
        first_name = parts[0]
        last_name = " ".join(parts[1:])
        if len(first_name) > 100 or len(last_name) > 100:
            raise serializers.ValidationError({
                "full_name": "First and last names must each be 100 characters or fewer."
            })
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({
                "confirm_password": "Passwords do not match."
            })
        try:
            validate_password(attrs["password"])
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": error.messages}) from error
        attrs["first_name"] = first_name
        attrs["last_name"] = last_name
        return attrs


class VendorSerializer(serializers.ModelSerializer):
    operational_settings = VendorOperationalSettingsSerializer(required=False)
    vendor_admin_account = VendorAdminAccountSerializer(required=False, write_only=True)

    def to_internal_value(self, data):
        for key in ("operational_settings", "vendor_admin_account"):
            if key not in data or not isinstance(data[key], str):
                continue
            try:
                parsed = json.loads(data[key])
            except (TypeError, ValueError):
                raise serializers.ValidationError({
                    key: "Provide valid JSON values."
                })
            data = data.dict() if hasattr(data, "dict") else dict(data)
            data[key] = parsed
        return super().to_internal_value(data)
    vendor_admin = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role="VENDOR_ADMIN", is_active=True),
        required=False,
        allow_null=True
    )

    def validate_vendor_admin(self, user):
        if user is None:
            return user
        if user.role != User.Role.VENDOR_ADMIN:
            raise serializers.ValidationError(
                "The assigned user must have the VENDOR_ADMIN role."
            )
        if not user.is_active:
            raise serializers.ValidationError(
                "The assigned administrator must be active."
            )
        current_vendor_id = self.instance.pk if self.instance else None
        if user.vendor_id not in (None, current_vendor_id):
            raise serializers.ValidationError(
                "This administrator is already assigned to another vendor."
            )
        if user.administered_vendors.exclude(pk=current_vendor_id).exists():
            raise serializers.ValidationError(
                "This administrator is already assigned to another vendor."
            )
        if current_vendor_id is not None:
            if (
                self.instance.vendor_admin_id not in (None, user.pk)
                or User.objects.filter(
                    role=User.Role.VENDOR_ADMIN,
                    vendor_id=current_vendor_id,
                ).exclude(pk=user.pk).exists()
            ):
                raise serializers.ValidationError(
                    "This vendor already has another administrator assigned."
                )
        return user

    def validate_hostname(self, value):
        if value in (None, ""):
            return value
        hostname = value.strip().lower().rstrip(".")
        if not re.fullmatch(
            r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.(?:localhost|easybox\.ke)",
            hostname,
        ):
            raise serializers.ValidationError(
                "Hostname must be a vendor subdomain under .localhost or .easybox.ke."
            )
        return hostname

    class Meta:
        model = Vendor
        fields = [
            "id",
            "business_name",
            "hostname",
            "logo",
            "contact_person",
            "phone_number",
            "email",
            "physical_address",
            "operating_areas",
            "status",
            "vendor_admin",
            "created_by",
            "created_at",
            "updated_at",
            "operational_settings",
            "vendor_admin_account",
        ]

    def validate(self, attrs):
        if self.instance is not None and attrs.get("vendor_admin_account") is not None:
            raise serializers.ValidationError({
                "vendor_admin_account": "Create the first administrator during vendor registration."
            })
        if attrs.get("vendor_admin") is not None and attrs.get("vendor_admin_account"):
            raise serializers.ValidationError({
                "vendor_admin": "Choose an existing administrator or create one, not both."
            })
        return attrs
        read_only_fields = [
            "id",
            "created_by",
            "created_at",
            "updated_at",
        ]

    @transaction.atomic
    def create(self, validated_data):
        operational_data = validated_data.pop("operational_settings", {})
        admin_account_data = validated_data.pop("vendor_admin_account", None)
        vendor_admin = validated_data.get("vendor_admin")
        vendor = super().create(validated_data)
        operational = VendorOperationalSettings.objects.create(vendor=vendor, **operational_data)
        request = self.context.get("request")
        if request is not None:
            record_vendor_configuration_audit(
                vendor=vendor,
                actor=request.user,
                category=VendorConfigurationAuditLog.Category.ORDER_SETTINGS,
                record_type="VendorOperationalSettings",
                record_id=operational.pk,
                new_values=VendorOperationalSettingsSerializer(operational).data,
            )
        if admin_account_data is not None:
            admin_account_data.pop("confirm_password")
            admin_account_data.pop("full_name")
            password = admin_account_data.pop("password")
            try:
                vendor_admin = User.objects.create_user(
                    password=password,
                    role=User.Role.VENDOR_ADMIN,
                    vendor=vendor,
                    **admin_account_data,
                )
            except IntegrityError as error:
                raise serializers.ValidationError({
                    "vendor_admin_account": "The phone number is already assigned to an account."
                }) from error
            vendor.vendor_admin = vendor_admin
            vendor.save(update_fields=("vendor_admin",))
            record_user_management_audit(
                self.context["request"].user,
                vendor_admin,
                UserManagementAuditLog.Action.CREATED,
                new_values={
                    "role": vendor_admin.role,
                    "vendor_id": str(vendor.pk),
                },
            )
        if vendor_admin is not None:
            previous_vendor_id = vendor_admin.vendor_id
            vendor_admin.vendor = vendor
            vendor_admin.save(update_fields=("vendor",))
            record_user_management_audit(
                self.context["request"].user,
                vendor_admin,
                UserManagementAuditLog.Action.VENDOR_ASSOCIATED,
                previous_values={
                    "vendor_id": (
                        str(previous_vendor_id) if previous_vendor_id else None
                    )
                },
                new_values={"vendor_id": str(vendor.pk)},
            )
        return vendor

    @transaction.atomic
    def update(self, instance, validated_data):
        operational_data = validated_data.pop("operational_settings", None)
        old_admin = instance.vendor_admin
        vendor_admin = validated_data.get("vendor_admin", old_admin)
        vendor = super().update(instance, validated_data)
        if operational_data is not None:
            operational, _ = VendorOperationalSettings.objects.get_or_create(vendor=vendor)
            previous = VendorOperationalSettingsSerializer(operational).data
            settings_serializer = VendorOperationalSettingsSerializer(
                operational, data=operational_data, partial=True
            )
            settings_serializer.is_valid(raise_exception=True)
            operational = settings_serializer.save()
            request = self.context.get("request")
            if request is not None:
                record_vendor_configuration_audit(
                    vendor=vendor,
                    actor=request.user,
                    category=VendorConfigurationAuditLog.Category.ORDER_SETTINGS,
                    record_type="VendorOperationalSettings",
                    record_id=operational.pk,
                    previous_values=previous,
                    new_values=VendorOperationalSettingsSerializer(operational).data,
                )
        if old_admin != vendor_admin:
            if old_admin is not None and old_admin.vendor_id == vendor.pk:
                old_admin.vendor = None
                old_admin.save(update_fields=("vendor",))
                record_user_management_audit(
                    self.context["request"].user,
                    old_admin,
                    UserManagementAuditLog.Action.VENDOR_UNASSOCIATED,
                    previous_values={"vendor_id": str(vendor.pk)},
                    new_values={"vendor_id": None},
                )
        if vendor_admin is not None and vendor_admin.vendor_id != vendor.pk:
            previous_vendor_id = vendor_admin.vendor_id
            vendor_admin.vendor = vendor
            vendor_admin.save(update_fields=("vendor",))
            record_user_management_audit(
                self.context["request"].user,
                vendor_admin,
                UserManagementAuditLog.Action.VENDOR_ASSOCIATED,
                previous_values={
                    "vendor_id": (
                        str(previous_vendor_id) if previous_vendor_id else None
                    )
                },
                new_values={"vendor_id": str(vendor.pk)},
            )
        return vendor


class VendorBranchSerializer(serializers.ModelSerializer):
    initial_dispatcher_ids = serializers.PrimaryKeyRelatedField(
        source="_initial_dispatchers",
        many=True,
        queryset=User.objects.filter(role=User.Role.DISPATCHER, is_active=True),
        required=False,
        write_only=True,
    )
    active_dispatcher_count = serializers.SerializerMethodField()

    class Meta:
        model = VendorBranch
        fields = (
            "id", "vendor", "name", "code", "physical_location",
            "contact_person", "contact_phone", "contact_email", "status",
            "active_dispatcher_count", "initial_dispatcher_ids", "created_at", "updated_at",
        )
        read_only_fields = ("id", "vendor", "created_at", "updated_at")

    def get_active_dispatcher_count(self, branch):
        return active_dispatcher_count(branch)

    def validate(self, attrs):
        initial_dispatchers = attrs.get("_initial_dispatchers", [])
        request = self.context.get("request")
        vendor = self.context.get("vendor")
        if vendor is None and self.instance is not None:
            vendor = self.instance.vendor
        if vendor is None and request is not None and request.user.role == User.Role.VENDOR_ADMIN:
            vendor_id = vendor_id_for_user(request.user)
            vendor = Vendor.objects.filter(pk=vendor_id).first() if vendor_id else None
        if any(dispatcher.vendor_id != getattr(vendor, "pk", None) for dispatcher in initial_dispatchers):
            raise serializers.ValidationError({
                "initial_dispatcher_ids": "Dispatchers must belong to this vendor."
            })
        requested_status = attrs.get("status", getattr(self.instance, "status", VendorBranch.Status.ACTIVE))
        if initial_dispatchers and requested_status != VendorBranch.Status.ACTIVE:
            raise serializers.ValidationError({
                "initial_dispatcher_ids": "Dispatchers can only be assigned to active branches."
            })
        currently_assigned = active_dispatcher_count(self.instance) if self.instance else 0
        if requested_status == VendorBranch.Status.ACTIVE and not (initial_dispatchers or currently_assigned):
            raise serializers.ValidationError({
                "status": "An active branch must have at least one active assigned Dispatcher."
            })
        return attrs

    def create(self, validated_data):
        initial_dispatchers = validated_data.pop("_initial_dispatchers", [])
        branch = super().create(validated_data)
        request = self.context.get("request")
        if request is not None:
            for dispatcher in sorted(initial_dispatchers, key=lambda user: str(user.pk)):
                assign_dispatcher(branch_id=branch.pk, dispatcher_id=dispatcher.pk, actor=request.user)
        return branch

    def update(self, instance, validated_data):
        initial_dispatchers = validated_data.pop("_initial_dispatchers", [])
        branch = super().update(instance, validated_data)
        request = self.context.get("request")
        if request is not None:
            for dispatcher in sorted(initial_dispatchers, key=lambda user: str(user.pk)):
                assign_dispatcher(branch_id=branch.pk, dispatcher_id=dispatcher.pk, actor=request.user)
        return branch


class BranchDispatcherAssignmentSerializer(serializers.ModelSerializer):
    dispatcher_name = serializers.SerializerMethodField()
    dispatcher_phone = serializers.CharField(source="dispatcher.phone_number", read_only=True)
    dispatcher_is_active = serializers.BooleanField(source="dispatcher.is_active", read_only=True)

    class Meta:
        model = BranchDispatcherAssignment
        fields = (
            "id", "branch", "dispatcher", "dispatcher_name", "dispatcher_phone",
            "dispatcher_is_active",
            "assigned_by", "assigned_at", "is_active", "revoked_by", "revoked_at",
        )
        read_only_fields = fields

    @staticmethod
    def get_dispatcher_name(assignment):
        return f"{assignment.dispatcher.first_name} {assignment.dispatcher.last_name}".strip()


class DispatcherAssignmentCreateSerializer(serializers.Serializer):
    dispatcher = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())


class BranchOperatingScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = BranchOperatingSchedule
        fields = ("id", "branch", "weekday", "opening_time", "closing_time", "is_closed")
        read_only_fields = ("id", "branch")

    def validate(self, attrs):
        if attrs.get("weekday", getattr(self.instance, "weekday", None)) not in range(7):
            raise serializers.ValidationError({"weekday": "Weekday must be between 0 and 6."})
        is_closed = attrs.get("is_closed", getattr(self.instance, "is_closed", False))
        opening = attrs.get("opening_time", getattr(self.instance, "opening_time", None))
        closing = attrs.get("closing_time", getattr(self.instance, "closing_time", None))
        if not is_closed and (opening is None or closing is None or opening >= closing):
            raise serializers.ValidationError(
                "Open schedules require opening and closing times in chronological order."
            )
        if is_closed and (opening is not None or closing is not None):
            raise serializers.ValidationError(
                "Closed schedules cannot include opening or closing times."
            )
        return attrs


class BranchTemporaryClosureSerializer(serializers.ModelSerializer):
    class Meta:
        model = BranchTemporaryClosure
        fields = ("id", "branch", "closure_date", "reason")
        read_only_fields = ("id", "branch")


class DeliveryServiceAreaSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryServiceArea
        fields = (
            "id", "vendor", "branch", "name", "description", "coverage",
            "is_active", "created_at", "updated_at",
        )
        read_only_fields = ("id", "vendor", "created_at", "updated_at")

    def validate_branch(self, branch):
        vendor = self.context.get("vendor")
        if vendor is not None and branch is not None and branch.vendor_id != vendor.pk:
            raise serializers.ValidationError("The branch must belong to this vendor.")
        return branch


class VendorIntegrationConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = VendorIntegrationConfig
        fields = (
            "id", "vendor", "provider", "store_identifier", "is_active",
            "sync_status", "last_synced_at", "last_error", "created_at", "updated_at",
        )
        read_only_fields = (
            "id", "vendor", "sync_status", "last_synced_at", "last_error",
            "created_at", "updated_at",
        )


class VendorNotificationPreferencesSerializer(serializers.ModelSerializer):
    class Meta:
        model = VendorNotificationPreferences
        fields = (
            "new_orders", "order_cancellations", "order_fulfilment",
            "failed_delivery", "delivery_completion", "operational_alerts",
            "updated_at",
        )
        read_only_fields = ("updated_at",)


class VendorConfigurationAuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = VendorConfigurationAuditLog
        fields = (
            "id", "vendor", "actor", "actor_name", "category", "record_type",
            "record_id", "previous_values", "new_values", "created_at",
        )
        read_only_fields = fields

    def get_actor_name(self, obj):
        return str(obj.actor) if obj.actor else "System"
