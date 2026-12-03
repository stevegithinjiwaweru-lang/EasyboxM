from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from django.core.exceptions import ValidationError
from django.db import transaction
from rest_framework.authtoken.models import Token

from .models import (
    User,
    UserManagementAuditLog,
    record_user_management_audit,
)
from vendors.models import BranchDispatcherAssignment, Vendor
from vendors.branch_assignments import ensure_dispatcher_can_be_deactivated


class CustomUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("phone_number", "first_name", "last_name", "email", "role", "vendor")


class CustomUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    model = User
    form = CustomUserChangeForm
    add_form = CustomUserCreationForm

    list_display = ("phone_number", "first_name", "last_name", "role", "vendor", "is_active", "is_staff")
    list_filter = ("role", "vendor", "is_active", "is_staff")
    search_fields = ("phone_number", "first_name", "last_name", "email")
    ordering = ("phone_number",)

    fieldsets = (
        (None, {"fields": ("phone_number", "password")}),
        ("Personal Information", {"fields": ("first_name", "last_name", "email")}),
        ("Organization", {"fields": ("role", "vendor")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Important Dates", {"fields": ("last_login", "date_joined")}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("phone_number", "first_name", "last_name", "email", "role", "vendor", "password1", "password2", "is_active", "is_staff"),
        }),
    )

    readonly_fields = ("last_login", "date_joined")
    filter_horizontal = ("groups", "user_permissions")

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

    def save_model(self, request, obj, form, change):
        with transaction.atomic():
            old_user = User.objects.select_for_update().get(pk=obj.pk) if change else None
            if old_user is not None and old_user.role == User.Role.DISPATCHER:
                if old_user.is_active and not obj.is_active:
                    ensure_dispatcher_can_be_deactivated(old_user)
                if (
                    (old_user.role != obj.role or old_user.vendor_id != obj.vendor_id)
                    and BranchDispatcherAssignment.objects.filter(
                        dispatcher=old_user,
                        is_active=True,
                    ).exists()
                ):
                    raise ValidationError(
                        "Revoke active branch assignments before changing Dispatcher role or vendor."
                    )
            if obj.role in (User.Role.RIDER, User.Role.SUPER_ADMIN) and obj.vendor_id:
                raise ValidationError(
                    "Riders and Super Admins cannot belong to a vendor."
                )
            if obj.role in (User.Role.VENDOR_ADMIN, User.Role.DISPATCHER):
                if obj.vendor_id is None:
                    raise ValidationError("Vendor users must be assigned to a vendor.")
            if obj.role == User.Role.VENDOR_ADMIN:
                vendor = Vendor.objects.select_for_update().get(pk=obj.vendor_id)
                if vendor.vendor_admin_id not in (None, obj.pk):
                    raise ValidationError("That vendor already has an administrator.")
                if obj.administered_vendors.exclude(pk=vendor.pk).exists():
                    raise ValidationError(
                        "A vendor administrator can administer only one vendor."
                    )

            if obj.role == User.Role.SUPER_ADMIN:
                obj.is_staff = True
                obj.is_superuser = True
            else:
                obj.is_staff = False
                obj.is_superuser = False

            super().save_model(request, obj, form, change)

            if old_user and old_user.role == User.Role.VENDOR_ADMIN:
                if (
                    old_user.vendor_id
                    and (
                        obj.role != User.Role.VENDOR_ADMIN
                        or obj.vendor_id != old_user.vendor_id
                    )
                ):
                    Vendor.objects.filter(
                        pk=old_user.vendor_id,
                        vendor_admin=obj,
                    ).update(vendor_admin=None)
            if obj.role == User.Role.VENDOR_ADMIN and obj.vendor_id:
                Vendor.objects.filter(pk=obj.vendor_id).update(vendor_admin=obj)

            password_changed = old_user is not None and old_user.password != obj.password
            deactivated = (
                old_user is not None and old_user.is_active and not obj.is_active
            )
            if password_changed or deactivated:
                Token.objects.filter(user=obj).delete()

            if old_user is None:
                action = UserManagementAuditLog.Action.CREATED
                previous_values = {}
                new_values = self.audit_values(obj)
            else:
                previous_values = self.audit_values(old_user)
                current_values = self.audit_values(obj)
                changed_fields = {
                    field
                    for field, value in current_values.items()
                    if previous_values.get(field) != value
                }
                previous_values = {
                    field: previous_values[field] for field in changed_fields
                }
                new_values = {
                    field: current_values[field] for field in changed_fields
                }
                if deactivated:
                    action = UserManagementAuditLog.Action.DEACTIVATED
                elif changed_fields:
                    action = UserManagementAuditLog.Action.UPDATED
                else:
                    action = None

            if action is not None:
                record_user_management_audit(
                    request.user,
                    obj,
                    action,
                    previous_values=previous_values,
                    new_values=new_values,
                )
            if password_changed:
                record_user_management_audit(
                    request.user,
                    obj,
                    UserManagementAuditLog.Action.PASSWORD_CHANGED,
                )

    @staticmethod
    def audit_values(user):
        return {
            "phone_number": user.phone_number,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "role": user.role,
            "vendor_id": str(user.vendor_id) if user.vendor_id else None,
            "is_active": user.is_active,
        }


@admin.register(UserManagementAuditLog)
class UserManagementAuditLogAdmin(admin.ModelAdmin):
    list_display = ("affected_user", "action", "actor", "created_at")
    list_filter = ("action", "created_at")
    search_fields = (
        "affected_user__phone_number",
        "actor__phone_number",
    )
    readonly_fields = (
        "actor",
        "affected_user",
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
