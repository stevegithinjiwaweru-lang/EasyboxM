from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from .models import Vendor


User = get_user_model()


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = (
        "business_name",
        "contact_person",
        "phone_number",
        "status",
        "vendor_admin",
        "created_at",
    )

    list_filter = ("status", "created_at")

    search_fields = (
        "business_name",
        "contact_person",
        "phone_number",
        "email",
    )

    readonly_fields = ("id", "created_at", "updated_at")
    exclude = ("created_by",)
    ordering = ("business_name",)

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
        if db_field.name == "vendor_admin":
            kwargs["queryset"] = User.objects.filter(
                role="VENDOR_ADMIN",
                is_active=True
            )
        return super().formfield_for_foreignkey(
            db_field, request, **kwargs
        )

    def save_model(self, request, obj, form, change):
        old_admin = None
        if change:
            old_admin = Vendor.objects.get(pk=obj.pk).vendor_admin
        vendor_admin = obj.vendor_admin
        if vendor_admin is not None:
            if (
                vendor_admin.role != User.Role.VENDOR_ADMIN
                or not vendor_admin.is_active
                or vendor_admin.vendor_id not in (None, obj.pk)
                or vendor_admin.administered_vendors.exclude(pk=obj.pk).exists()
            ):
                raise ValidationError(
                    "The administrator must be active and assigned to this vendor only."
                )
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
        if old_admin != vendor_admin:
            if old_admin is not None and old_admin.vendor_id == obj.pk:
                old_admin.vendor = None
                old_admin.save(update_fields=("vendor",))
        if vendor_admin is not None and vendor_admin.vendor_id != obj.pk:
            vendor_admin.vendor = obj
            vendor_admin.save(update_fields=("vendor",))
