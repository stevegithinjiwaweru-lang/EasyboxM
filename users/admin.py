from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from django.core.exceptions import ValidationError
from rest_framework.authtoken.models import Token

from .models import User
from vendors.models import Vendor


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
        old_user = User.objects.get(pk=obj.pk) if change else None
        if obj.role in (User.Role.RIDER, User.Role.SUPER_ADMIN) and obj.vendor_id:
            raise ValidationError("Riders and Super Admins cannot belong to a vendor.")
        if obj.role == User.Role.VENDOR_ADMIN and obj.vendor_id:
            vendor = Vendor.objects.get(pk=obj.vendor_id)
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
        if old_user and old_user.is_active and not obj.is_active:
            Token.objects.filter(user=obj).delete()
