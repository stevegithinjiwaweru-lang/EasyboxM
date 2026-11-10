from django.contrib import admin
from django.contrib.auth import get_user_model

from .models import Order, OrderAuditLog

User = get_user_model()


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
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
        previous = None
        if change:
            previous = Order.objects.get(pk=obj.pk)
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
