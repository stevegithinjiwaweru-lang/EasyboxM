from rest_framework.permissions import BasePermission


def vendor_id_for_user(user):
    if not user.is_authenticated or user.role not in (
        "VENDOR_ADMIN",
        "DISPATCHER",
    ):
        return None

    if user.role == "DISPATCHER":
        vendor_id = user.vendor_id
        return _active_vendor_id(vendor_id)

    from vendors.models import Vendor

    administered_vendor_ids = list(
        Vendor.objects.filter(vendor_admin=user).values_list("pk", flat=True)
    )
    if user.vendor_id:
        if any(vendor_id != user.vendor_id for vendor_id in administered_vendor_ids):
            return None
        return _active_vendor_id(user.vendor_id)
    if len(administered_vendor_ids) == 1:
        return _active_vendor_id(administered_vendor_ids[0])
    return None


def _active_vendor_id(vendor_id):
    if vendor_id is None:
        return None
    from vendors.models import Vendor

    vendor = Vendor.objects.filter(
        pk=vendor_id,
        status=Vendor.Status.ACTIVE,
    ).first()
    if vendor is None:
        return None
    from vendors.models import VendorOperationalSettings

    settings = VendorOperationalSettings.objects.filter(vendor=vendor).first()
    return vendor_id if settings is None or settings.vendor_portal_enabled else None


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
        if not (user and user.is_authenticated and user.is_active):
            return False
        from vendors.tenancy import ensure_user_matches_request_vendor

        ensure_user_matches_request_vendor(request, user)
        return True
