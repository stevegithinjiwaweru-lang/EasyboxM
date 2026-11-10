from django.contrib.auth import get_user_model
from rest_framework import serializers

from orders.models import Order
from users.api.permissions import vendor_id_for_user
from vendors.models import Vendor

User = get_user_model()


class OrderSerializer(serializers.ModelSerializer):
    vendor = serializers.PrimaryKeyRelatedField(
        queryset=Vendor.objects.all(),
        required=False,
    )

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "vendor",
            "source",
            "external_order_id",
            "customer_name",
            "customer_phone",
            "customer_email",
            "delivery_address",
            "delivery_area",
            "store_collection_point",
            "delivery_instructions",
            "delivery_notes",
            "rider",
            "status",
            "delivery_outcome",
            "completed_at",
            "payment_method",
            "payment_status",
            "total_amount",
            "delivery_fee",
            "notes",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "order_number",
            "rider",
            "status",
            "delivery_outcome",
            "completed_at",
            "payment_status",
            "created_by",
            "created_at",
            "updated_at",
        ]

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        fields["vendor"].required = self.instance is None
        if request is not None and request.user.role != User.Role.SUPER_ADMIN:
            vendor_id = vendor_id_for_user(request.user)
            fields["vendor"].queryset = (
                Vendor.objects.filter(pk=vendor_id)
                if vendor_id
                else Vendor.objects.none()
            )
        return fields

    def validate_vendor(self, vendor):
        if self.instance is not None and vendor.pk != self.instance.vendor_id:
            raise serializers.ValidationError(
                "An order cannot be moved to another vendor."
            )
        if self.instance is None and vendor.status != Vendor.Status.ACTIVE:
            raise serializers.ValidationError(
                "Orders can only be created for active vendors."
            )
        request = self.context.get("request")
        if request is not None and request.user.role != User.Role.SUPER_ADMIN:
            vendor_id = vendor_id_for_user(request.user)
            if vendor_id is None or vendor.pk != vendor_id:
                raise serializers.ValidationError(
                    "You can only create orders for your assigned vendor."
                )
        return vendor


class RiderAssignmentSerializer(serializers.Serializer):
    rider = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(
            role=User.Role.RIDER,
            is_active=True,
        )
    )


class DeliveryUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=(
            Order.Status.PICKED_UP,
            Order.Status.IN_TRANSIT,
            Order.Status.DELIVERED,
            Order.Status.FAILED,
        )
    )
    delivery_notes = serializers.CharField(required=False, allow_blank=True)


class OrderHistorySerializer(serializers.ModelSerializer):
    vendor_name = serializers.CharField(source="vendor.business_name", read_only=True)

    class Meta:
        model = Order
        fields = (
            "id",
            "order_number",
            "vendor",
            "vendor_name",
            "customer_name",
            "customer_phone",
            "status",
            "delivery_outcome",
            "delivery_notes",
            "completed_at",
        )
