from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db import transaction

from .models import (
    Order,
    OrderAuditLog,
    is_valid_order_status_transition,
)

User = get_user_model()


class OrderAdminForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = "__all__"

    def clean(self):
        cleaned_data = super().clean()
        if self.instance._state.adding:
            if cleaned_data.get("status", Order.Status.PENDING) != Order.Status.PENDING:
                self.add_error("status", "New orders must start as pending.")
            if cleaned_data.get("rider") is not None:
                self.add_error("rider", "A rider can only be assigned to a ready order.")
            return cleaned_data

        previous = Order.objects.select_for_update().get(pk=self.instance.pk)
        new_status = cleaned_data.get("status", previous.status)
        new_rider = cleaned_data.get("rider", previous.rider)
        rider_changed = previous.rider_id != getattr(new_rider, "pk", None)

        if (
            new_status != previous.status
            and not is_valid_order_status_transition(previous.status, new_status)
        ):
            self.add_error("status", "This is not a valid order status transition.")
        if new_status == Order.Status.ASSIGNED and new_rider is None:
            self.add_error("rider", "An assigned order must have a rider.")
        if rider_changed and not (
            previous.status == Order.Status.READY_FOR_PICKUP
            and new_status == Order.Status.ASSIGNED
            and previous.rider_id is None
        ) and new_status != Order.Status.CANCELLED:
            self.add_error("rider", "A rider can only be assigned to a ready order.")

        if new_status == Order.Status.CANCELLED and previous.rider_id is not None:
            cleaned_data["rider"] = None
            self.instance.rider = None
        return cleaned_data


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    form = OrderAdminForm

    list_display = (
        "order_number",
        "vendor",
        "customer_name",
        "customer_phone",
        "status",
        "payment_status",
        "total_amount",
        "rider",
        "created_at",
    )
    list_filter = (
        "status",
        "payment_status",
        "payment_method",
        "source",
        "created_at",
    )
    search_fields = (
        "order_number",
        "customer_name",
        "customer_phone",
        "vendor__business_name",
    )
    readonly_fields = (
        "id",
        "order_number",
        "created_at",
        "updated_at",
    )
    ordering = ("-created_at",)
    list_per_page = 25

    def has_module_permission(self, request):
        return request.user.is_active and request.user.role == User.Role.SUPER_ADMIN

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_delete_permission(self, request, obj=None):
        return False

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "rider":
            kwargs["queryset"] = User.objects.filter(
                role=User.Role.RIDER,
                is_active=True,
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def save_model(self, request, obj, form, change):
        with transaction.atomic():
            previous = None
            if change:
                previous = Order.objects.select_for_update().get(pk=obj.pk)
                if obj.status == Order.Status.CANCELLED:
                    obj.rider = None
            super().save_model(request, obj, form, change)

            if previous is None:
                action = OrderAuditLog.Action.CREATED
                old_values = {}
            else:
                old_values = self.audit_values(previous)
                new_values = self.audit_values(obj)
                changed = {
                    key: value
                    for key, value in new_values.items()
                    if old_values.get(key) != value
                }
                if not changed:
                    return
                old_values = {key: old_values.get(key) for key in changed}
                new_values = changed
                if previous.status != obj.status and obj.status == Order.Status.CANCELLED:
                    action = OrderAuditLog.Action.CANCELLED
                elif previous.rider_id != obj.rider_id:
                    action = OrderAuditLog.Action.RIDER_ASSIGNED
                elif previous.status != obj.status:
                    action = OrderAuditLog.Action.DELIVERY_UPDATED
                else:
                    action = OrderAuditLog.Action.EDITED
            if previous is None:
                new_values = self.audit_values(obj)
            OrderAuditLog.objects.create(
                order=obj,
                actor=request.user,
                action=action,
                previous_values=old_values,
                new_values=new_values,
            )

    @staticmethod
    def audit_values(order):
        return {
            "vendor_id": str(order.vendor_id),
            "customer_name": order.customer_name,
            "customer_phone": order.customer_phone,
            "status": order.status,
            "rider_id": str(order.rider_id) if order.rider_id else None,
            "delivery_outcome": order.delivery_outcome,
            "payment_method": order.payment_method,
            "total_amount": str(order.total_amount),
        }


@admin.register(OrderAuditLog)
class OrderAuditLogAdmin(admin.ModelAdmin):
    list_display = ("order", "action", "actor", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("order__order_number", "actor__phone_number")
    readonly_fields = (
        "order",
        "actor",
        "action",
        "previous_values",
        "new_values",
        "created_at",
    )
    ordering = ("-created_at",)

    def has_module_permission(self, request):
        return request.user.is_active and request.user.role == User.Role.SUPER_ADMIN

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
