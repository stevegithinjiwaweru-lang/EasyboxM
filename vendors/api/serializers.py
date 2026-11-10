from rest_framework import serializers
from django.db import transaction

from vendors.models import Vendor
from users.models import User


class VendorSerializer(serializers.ModelSerializer):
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

    class Meta:
        model = Vendor
        fields = [
            "id",
            "business_name",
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
        ]
        read_only_fields = [
            "id",
            "created_by",
            "created_at",
            "updated_at",
        ]

    @transaction.atomic
    def create(self, validated_data):
        vendor_admin = validated_data.get("vendor_admin")
        vendor = super().create(validated_data)
        if vendor_admin is not None:
            vendor_admin.vendor = vendor
            vendor_admin.save(update_fields=("vendor",))
        return vendor

    @transaction.atomic
    def update(self, instance, validated_data):
        old_admin = instance.vendor_admin
        vendor_admin = validated_data.get("vendor_admin", old_admin)
        vendor = super().update(instance, validated_data)
        if old_admin != vendor_admin:
            if old_admin is not None and old_admin.vendor_id == vendor.pk:
                old_admin.vendor = None
                old_admin.save(update_fields=("vendor",))
        if vendor_admin is not None and vendor_admin.vendor_id != vendor.pk:
            vendor_admin.vendor = vendor
            vendor_admin.save(update_fields=("vendor",))
        return vendor
