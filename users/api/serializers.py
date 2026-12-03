from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from rest_framework import serializers
from rest_framework.authtoken.models import Token

from users.models import UserManagementAuditLog, record_user_management_audit
from vendors.models import Vendor
from vendors.branch_assignments import (
    ensure_dispatcher_can_be_deactivated,
    revoke_all_dispatcher_assignments,
)
from .permissions import vendor_id_for_user
from vendors.tenancy import ensure_user_matches_request_vendor

User = get_user_model()
_DUMMY_PASSWORD_HASH = make_password("unusable-login-password")


class LoginSerializer(serializers.Serializer):
    phone_number = serializers.CharField(required=False)
    email = serializers.EmailField(required=False)
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        phone_number = attrs.get("phone_number")
        email = attrs.get("email")
        password = attrs["password"]
        if bool(phone_number) == bool(email):
            raise serializers.ValidationError(
                "Provide either a phone number or an email address."
            )

        if email:
            matching_users = User.objects.filter(
                email__iexact=email,
                role__in=(User.Role.SUPER_ADMIN, User.Role.VENDOR_ADMIN),
            )
            if matching_users.count() != 1:
                check_password(password, _DUMMY_PASSWORD_HASH)
                raise serializers.ValidationError("Invalid credentials.")
            user = matching_users.first()
            password_is_valid = user.check_password(password)
            if not user.is_active or not password_is_valid:
                raise serializers.ValidationError("Invalid credentials.")
            otp_required = user.role == User.Role.SUPER_ADMIN
            if user.role == User.Role.VENDOR_ADMIN:
                vendor = user.vendor or user.administered_vendors.first()
                settings = getattr(vendor, "operational_settings", None) if vendor else None
                otp_required = settings is None or settings.otp_authentication_enabled
            attrs["otp_required"] = otp_required
        else:
            user = authenticate(
                request=self.context.get("request"),
                phone_number=phone_number,
                password=password,
            )

        if user is None or not user.is_active:
            raise serializers.ValidationError("Invalid credentials.")
        if not email and user.role in (
            User.Role.SUPER_ADMIN,
            User.Role.VENDOR_ADMIN,
        ):
            raise serializers.ValidationError("Invalid credentials.")
        ensure_user_matches_request_vendor(self.context.get("request"), user)
        attrs["user"] = user
        return attrs


class ManagedUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True)
    vendor = serializers.PrimaryKeyRelatedField(
        queryset=Vendor.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = User
        fields = (
            "id",
            "phone_number",
            "email",
            "first_name",
            "last_name",
            "role",
            "vendor",
            "is_active",
            "password",
        )
        read_only_fields = ("id",)

    def get_fields(self):
        fields = super().get_fields()
        if self.instance is not None:
            fields["password"].required = False
        return fields

    def validate_password(self, password):
        validate_password(password)
        return password

    @staticmethod
    def vendor_admin_conflicts(vendor):
        return User.objects.filter(role=User.Role.VENDOR_ADMIN).filter(
            Q(vendor=vendor) | Q(administered_vendors__pk=vendor.pk)
        ).distinct()

    def validate(self, attrs):
        request = self.context["request"]
        actor = request.user
        role = attrs.get("role", self.instance.role if self.instance else None)
        vendor = attrs.get("vendor", self.instance.vendor if self.instance else None)
        email = attrs.get("email", self.instance.email if self.instance else None)

        if role == User.Role.VENDOR_ADMIN and not email:
            raise serializers.ValidationError(
                {"email": "A Vendor Admin must have an email address to sign in."}
            )
        if role in (User.Role.SUPER_ADMIN, User.Role.VENDOR_ADMIN) and email:
            existing_admin_email = User.objects.filter(
                email__iexact=email,
                role__in=(User.Role.SUPER_ADMIN, User.Role.VENDOR_ADMIN),
            )
            if self.instance is not None:
                existing_admin_email = existing_admin_email.exclude(pk=self.instance.pk)
            if existing_admin_email.exists():
                raise serializers.ValidationError(
                    {"email": "This email is already used by an administrator account."}
                )

        if self.instance is not None:
            if "vendor" in attrs:
                raise serializers.ValidationError(
                    "Vendor assignments cannot be changed here."
                )
            if actor.role == User.Role.VENDOR_ADMIN:
                if self.instance.role not in (
                    User.Role.DISPATCHER,
                    User.Role.VENDOR_ADMIN,
                ):
                    raise serializers.ValidationError(
                        "Vendor administrators can manage vendor users only."
                    )
                if "role" in attrs:
                    if attrs["role"] not in (User.Role.VENDOR_ADMIN, User.Role.DISPATCHER):
                        raise serializers.ValidationError(
                            {"role": "Only vendor-level roles may be assigned."}
                        )
                    if self.instance.pk == actor.pk:
                        raise serializers.ValidationError(
                            {"role": "You cannot change your own role."}
                        )
                    vendor_id = vendor_id_for_user(actor)
                    if attrs["role"] != self.instance.role and Vendor.objects.filter(
                        pk=vendor_id,
                        vendor_admin=self.instance,
                    ).exists():
                        raise serializers.ValidationError(
                            {"role": "The primary Vendor Admin role can only be changed by Super Admin."}
                        )
            return attrs

        if actor.role == User.Role.VENDOR_ADMIN:
            assigned_vendor_id = vendor_id_for_user(actor)
            if role not in (User.Role.DISPATCHER, User.Role.VENDOR_ADMIN) or not assigned_vendor_id:
                raise serializers.ValidationError(
                    "Vendor administrators may create vendor users for their vendor only."
                )
            if vendor is not None and vendor.pk != assigned_vendor_id:
                raise serializers.ValidationError(
                    "You can only create users for your assigned vendor."
                )
            attrs["vendor"] = Vendor.objects.get(pk=assigned_vendor_id)
        elif role == User.Role.RIDER:
            if vendor is not None:
                raise serializers.ValidationError(
                    "Riders are Easybox-managed and cannot belong to a vendor."
                )
            attrs["vendor"] = None
        elif role == User.Role.SUPER_ADMIN:
            if vendor is not None:
                raise serializers.ValidationError(
                    "Super administrators cannot be assigned to a vendor."
                )
            attrs["vendor"] = None
        elif role in (User.Role.VENDOR_ADMIN, User.Role.DISPATCHER):
            if vendor is None:
                raise serializers.ValidationError(
                    "Vendor users must be assigned to a vendor."
                )
            if role == User.Role.VENDOR_ADMIN and actor.role == User.Role.SUPER_ADMIN:
                if (
                    vendor.vendor_admin_id is not None
                    or self.vendor_admin_conflicts(vendor).exists()
                ):
                    raise serializers.ValidationError(
                        "That vendor already has an administrator."
                    )
        else:
            raise serializers.ValidationError("A valid user role is required.")

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        password = validated_data.pop("password")
        vendor = validated_data.get("vendor")
        actor = self.context["request"].user
        if validated_data.get("role") == User.Role.VENDOR_ADMIN and actor.role == User.Role.SUPER_ADMIN:
            vendor = Vendor.objects.select_for_update().get(pk=vendor.pk)
            if (
                vendor.vendor_admin_id is not None
                or self.vendor_admin_conflicts(vendor).exists()
            ):
                raise serializers.ValidationError(
                    {"vendor": "That vendor already has an administrator."}
                )
            validated_data["vendor"] = vendor
        if validated_data.get("role") == User.Role.SUPER_ADMIN:
            validated_data["is_staff"] = True
            validated_data["is_superuser"] = True
        user = User.objects.create_user(password=password, **validated_data)
        if (
            user.role == User.Role.VENDOR_ADMIN
            and vendor is not None
            and actor.role == User.Role.SUPER_ADMIN
        ):
            vendor.vendor_admin = user
            vendor.save(update_fields=("vendor_admin",))
        record_user_management_audit(
            actor,
            user,
            UserManagementAuditLog.Action.CREATED,
            new_values={
                "role": user.role,
                "vendor_id": str(user.vendor_id) if user.vendor_id else None,
            },
        )
        return user

    @transaction.atomic
    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        password_changed = password is not None
        was_active = instance.is_active
        actor = self.context["request"].user
        new_role = validated_data.get("role", instance.role)
        if instance.role == User.Role.DISPATCHER and new_role != User.Role.DISPATCHER:
            try:
                revoke_all_dispatcher_assignments(
                    dispatcher_id=instance.pk,
                    actor=actor,
                )
            except DjangoValidationError as error:
                raise serializers.ValidationError(error.messages[0])
        if (
            was_active
            and validated_data.get("is_active", True) is False
            and instance.role == User.Role.DISPATCHER
        ):
            try:
                ensure_dispatcher_can_be_deactivated(instance)
            except DjangoValidationError as error:
                raise serializers.ValidationError(error.messages[0])
        if (
            was_active
            and validated_data.get("is_active", True) is False
            and instance.role == User.Role.VENDOR_ADMIN
            and self.context["request"].user.role == User.Role.VENDOR_ADMIN
        ):
            vendor_id = vendor_id_for_user(instance)
            if Vendor.objects.filter(pk=vendor_id, vendor_admin=instance).exists():
                raise serializers.ValidationError(
                    "The primary Vendor Admin account can only be deactivated by Super Admin."
                )
            active_admins = User.objects.filter(
                role=User.Role.VENDOR_ADMIN,
                is_active=True,
            ).filter(Q(vendor_id=vendor_id) | Q(administered_vendors__pk=vendor_id)).distinct()
            if vendor_id is not None and not active_admins.exclude(pk=instance.pk).exists():
                raise serializers.ValidationError(
                    "A vendor must retain at least one active Vendor Admin."
                )
        previous_values = {}
        new_values = {}
        for field in validated_data:
            previous_value = getattr(instance, field)
            new_value = validated_data[field]
            if field == "vendor":
                previous_value = previous_value.pk if previous_value else None
                new_value = new_value.pk if new_value else None
            if previous_value != new_value:
                if field == "vendor":
                    previous_value = (
                        str(previous_value) if previous_value is not None else None
                    )
                    new_value = str(new_value) if new_value is not None else None
                previous_values[field] = previous_value
                new_values[field] = new_value
        user = super().update(instance, validated_data)
        if password_changed:
            user.set_password(password)
            user.save(update_fields=("password",))
            Token.objects.filter(user=user).delete()
        if was_active and not user.is_active:
            Token.objects.filter(user=user).delete()
            action = UserManagementAuditLog.Action.DEACTIVATED
        elif new_values:
            action = UserManagementAuditLog.Action.UPDATED
        elif password_changed:
            action = UserManagementAuditLog.Action.PASSWORD_CHANGED
        else:
            action = None

        if action is not None:
            record_user_management_audit(
                actor,
                user,
                action,
                previous_values=previous_values,
                new_values=new_values,
            )
        if password_changed and action != UserManagementAuditLog.Action.PASSWORD_CHANGED:
            record_user_management_audit(
                actor,
                user,
                UserManagementAuditLog.Action.PASSWORD_CHANGED,
            )
        return user


class RiderActivationSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "phone_number", "email", "first_name", "last_name", "is_active")
        read_only_fields = ("id", "phone_number", "email", "first_name", "last_name")

    def update(self, instance, validated_data):
        was_active = instance.is_active
        rider = super().update(instance, validated_data)
        if was_active and not rider.is_active:
            rider.is_available = False
            rider.save(update_fields=("is_available",))
            Token.objects.filter(user=rider).delete()
            action = UserManagementAuditLog.Action.DEACTIVATED
        elif was_active != rider.is_active:
            action = UserManagementAuditLog.Action.UPDATED
        else:
            action = None
        if action is not None:
            record_user_management_audit(
                self.context["request"].user,
                rider,
                action,
                previous_values={"is_active": was_active},
                new_values={"is_active": rider.is_active},
            )
        return rider


class RiderCreateSerializer(ManagedUserSerializer):
    role = serializers.ChoiceField(
        choices=User.Role.choices,
        read_only=True,
        default=User.Role.RIDER,
    )
    vendor = serializers.PrimaryKeyRelatedField(
        read_only=True,
        default=None,
    )

    def validate(self, attrs):
        attrs["role"] = User.Role.RIDER
        attrs["vendor"] = None
        return super().validate(attrs)
