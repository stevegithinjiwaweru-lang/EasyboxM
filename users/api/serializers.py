from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.db.models import Q
from rest_framework import serializers
from rest_framework.authtoken.models import Token

from vendors.models import Vendor
from .permissions import vendor_id_for_user

User = get_user_model()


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
                role=User.Role.VENDOR_ADMIN,
            )
            if matching_users.count() != 1:
                raise serializers.ValidationError(
                    "Invalid email address or password."
                )
            user = matching_users.first()
            if not user.check_password(password):
                raise serializers.ValidationError(
                    "Invalid email address or password."
                )
        else:
            user = authenticate(
                request=self.context.get("request"),
                phone_number=phone_number,
                password=password,
            )

        if user is None:
            raise serializers.ValidationError(
                "Invalid phone number or password."
            )
        if not user.is_active:
            raise serializers.ValidationError("This account is inactive.")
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

        if self.instance is not None:
            if "role" in attrs or "vendor" in attrs:
                raise serializers.ValidationError(
                    "User role and vendor assignments cannot be changed here."
                )
            if actor.role == User.Role.VENDOR_ADMIN:
                if self.instance.role != User.Role.DISPATCHER:
                    raise serializers.ValidationError(
                        "Vendor administrators can manage dispatchers only."
                    )
            return attrs

        if actor.role == User.Role.VENDOR_ADMIN:
            assigned_vendor_id = vendor_id_for_user(actor)
            if role != User.Role.DISPATCHER or not assigned_vendor_id:
                raise serializers.ValidationError(
                    "Vendor administrators may create dispatchers for their vendor only."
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
            if role == User.Role.VENDOR_ADMIN:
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
        if validated_data.get("role") == User.Role.VENDOR_ADMIN:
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
        if user.role == User.Role.VENDOR_ADMIN and vendor is not None:
            vendor.vendor_admin = user
            vendor.save(update_fields=("vendor_admin",))
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        was_active = instance.is_active
        user = super().update(instance, validated_data)
        if password:
            user.set_password(password)
            user.save(update_fields=("password",))
        if was_active and not user.is_active:
            Token.objects.filter(user=user).delete()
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
            Token.objects.filter(user=rider).delete()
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
