from django.http import Http404
from rest_framework.exceptions import PermissionDenied

from vendors.models import Vendor
from users.models import User


_BASE_HOSTS = {
    "localhost",
    "127.0.0.1",
    "testserver",
    "easybox.ke",
    "www.easybox.ke",
    "api.easybox.ke",
}


def _tenant_hostname_from_request(request):
    hostname = request.get_host().partition(":")[0].lower().rstrip(".")
    if hostname in _BASE_HOSTS:
        return None

    if hostname.endswith(".localhost"):
        return hostname
    if hostname.endswith(".easybox.ke") and hostname not in {
        "admin.easybox.ke",
        "static.easybox.ke",
    }:
        return hostname
    return None


def vendor_for_request(request, *, require_active=False):
    hostname = _tenant_hostname_from_request(request)
    if hostname is None:
        return None
    vendor = Vendor.objects.filter(hostname__iexact=hostname).first()
    if vendor is None:
        raise Http404("This vendor portal is not registered.")
    if require_active and vendor.status != Vendor.Status.ACTIVE:
        raise PermissionDenied("This vendor account is not active.")
    return vendor


def ensure_user_matches_request_vendor(request, user):
    vendor = vendor_for_request(request, require_active=True)
    if vendor is None:
        return
    from users.api.permissions import vendor_id_for_user

    if (
        user.role not in (User.Role.VENDOR_ADMIN, User.Role.DISPATCHER)
        or vendor_id_for_user(user) != vendor.pk
    ):
        raise PermissionDenied("These credentials are not authorized for this vendor.")
