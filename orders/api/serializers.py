from django.contrib.auth import get_user_model
from rest_framework import serializers

from orders.models import Order, RiderDeliveryRecord
from users.api.permissions import vendor_id_for_user
from vendors.models import BranchDispatcherAssignment, Vendor, VendorBranch

User = get_user_model()


class OrderSerializer(serializers.ModelSerializer):
    vendor_name = serializers.CharField(source="vendor.business_name", read_only=True)
    branch_name = serializers.CharField(source="branch.name", read_only=True, allow_null=True)
    rider_name = serializers.SerializerMethodField()
    vendor = serializers.PrimaryKeyRelatedField(
        queryset=Vendor.objects.all(),
        required=False,
    )
    branch = serializers.PrimaryKeyRelatedField(
        queryset=VendorBranch.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "vendor",
            "vendor_name",
            "branch",
            "branch_name",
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
            "rider_name",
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
        fields["branch"].required = self.instance is None
        if request is not None and request.user.role != User.Role.SUPER_ADMIN:
            vendor_id = vendor_id_for_user(request.user)
            fields["vendor"].queryset = (
                Vendor.objects.filter(pk=vendor_id)
                if vendor_id
                else Vendor.objects.none()
            )
        if request is not None and request.user.role == User.Role.DISPATCHER:
            vendor_id = vendor_id_for_user(request.user)
            fields["branch"].queryset = VendorBranch.objects.filter(
                vendor_id=vendor_id,
                status=VendorBranch.Status.ACTIVE,
                dispatcher_assignments__dispatcher=request.user,
                dispatcher_assignments__is_active=True,
            ).distinct() if vendor_id else VendorBranch.objects.none()
        return fields

    def validate_branch(self, branch):
        if branch is None:
            return branch
        request = self.context.get("request")
        vendor = self.initial_data.get("vendor") if self.instance is None else self.instance.vendor_id
        if self.instance is None and vendor:
            try:
                vendor_id = str(vendor.pk) if isinstance(vendor, Vendor) else str(vendor)
            except AttributeError:
                vendor_id = str(vendor)
        else:
            vendor_id = str(self.instance.vendor_id) if self.instance else None
        if vendor_id and str(branch.vendor_id) != vendor_id:
            raise serializers.ValidationError("The branch must belong to the order vendor.")
        if self.instance is None and branch.status != VendorBranch.Status.ACTIVE:
            raise serializers.ValidationError("Orders can only be created for active branches.")
        if request is not None and request.user.role == User.Role.DISPATCHER:
            if branch.status != VendorBranch.Status.ACTIVE or not BranchDispatcherAssignment.objects.filter(
                branch=branch,
                dispatcher=request.user,
                is_active=True,
            ).exists():
                raise serializers.ValidationError("You are not assigned to this active branch.")
        return branch

    def validate(self, attrs):
        request = self.context.get("request")
        if request is None:
            return attrs
        vendor = attrs.get("vendor", self.instance.vendor if self.instance else None)
        branch = attrs.get("branch", self.instance.branch if self.instance else None)
        if branch is not None and vendor is not None and branch.vendor_id != vendor.pk:
            raise serializers.ValidationError({"branch": "The branch must belong to the order vendor."})
        if request.user.role == User.Role.DISPATCHER and branch is None:
            raise serializers.ValidationError({"branch": "Select one of your assigned branches."})
        if self.instance is None and branch is None:
            raise serializers.ValidationError({"branch": "Select an active branch for this order."})
        return attrs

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

    @staticmethod
    def get_rider_name(order):
        if order.rider_id is None:
            return None
        return f"{order.rider.first_name} {order.rider.last_name}".strip()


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
            Order.Status.ACCEPTED,
            Order.Status.IN_TRANSIT,
            Order.Status.DELIVERED,
            Order.Status.FAILED,
        )
    )
    delivery_notes = serializers.CharField(required=False, allow_blank=True)
    customer_name = serializers.CharField(required=False, allow_blank=True, max_length=255)
    comments = serializers.CharField(required=False, allow_blank=True)
    photo = serializers.ImageField(required=False)
    failure_reason = serializers.ChoiceField(
        choices=RiderDeliveryRecord.FailureReason.choices,
        required=False,
    )
    latitude = serializers.DecimalField(
        max_digits=9,
        decimal_places=6,
        min_value=-90,
        max_value=90,
        required=False,
    )
    longitude = serializers.DecimalField(
        max_digits=9,
        decimal_places=6,
        min_value=-180,
        max_value=180,
        required=False,
    )

    def validate(self, attrs):
        status_value = attrs["status"]
        if status_value == Order.Status.DELIVERED and not attrs.get("photo"):
            raise serializers.ValidationError(
                {"photo": "A delivery photo is required to complete an order."}
            )
        if status_value == Order.Status.FAILED:
            if not attrs.get("failure_reason"):
                raise serializers.ValidationError(
                    {"failure_reason": "Select a reason for the failed delivery."}
                )
            if (
                attrs["failure_reason"] == RiderDeliveryRecord.FailureReason.OTHER
                and not attrs.get("comments", "").strip()
            ):
                raise serializers.ValidationError(
                    {"comments": "Explain the reason when selecting Other."}
                )
        if ("latitude" in attrs) != ("longitude" in attrs):
            raise serializers.ValidationError(
                "Provide both latitude and longitude, or neither."
            )
        return attrs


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
