from rest_framework.permissions import BasePermission


def vendor_id_for_user(user):
    if not user.is_authenticated or user.role not in (
        "VENDOR_ADMIN",
        "DISPATCHER",
    ):
        return None

    if user.role == "DISPATCHER":
        return user.vendor_id

    from vendors.models import Vendor

    administered_vendor_ids = list(
        Vendor.objects.filter(vendor_admin=user).values_list("pk", flat=True)
    )
    if user.vendor_id:
        if Vendor.objects.filter(
            pk=user.vendor_id,
            vendor_admin__isnull=False,
        ).exclude(vendor_admin=user).exists():
            return None
        if any(vendor_id != user.vendor_id for vendor_id in administered_vendor_ids):
            return None
        return user.vendor_id
    if len(administered_vendor_ids) == 1:
        return administered_vendor_ids[0]
    return None


class RolePermission(BasePermission):
    allowed_roles = ()

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated and user.is_active and user.role in self.allowed_roles
        )


class IsSuperAdmin(RolePermission):
    allowed_roles = ("SUPER_ADMIN",)


class IsVendorAdmin(RolePermission):
    allowed_roles = ("VENDOR_ADMIN",)


class IsDispatcher(RolePermission):
    allowed_roles = ("DISPATCHER",)


class IsRider(RolePermission):
    allowed_roles = ("RIDER",)


class IsSuperAdminOrDispatcher(RolePermission):
    allowed_roles = ("SUPER_ADMIN", "DISPATCHER")


class IsSuperAdminOrVendorAdmin(RolePermission):
    allowed_roles = ("SUPER_ADMIN", "VENDOR_ADMIN")


class IsActiveUser(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active)
