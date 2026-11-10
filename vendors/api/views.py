from rest_framework import generics
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated

from .serializers import VendorSerializer
from vendors.models import Vendor
from users.api.permissions import IsActiveUser, vendor_id_for_user


class VendorListCreateView(generics.ListCreateAPIView):
    serializer_class = VendorSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get_queryset(self):
        user = self.request.user

        if user.role == "SUPER_ADMIN":
            return Vendor.objects.all()

        vendor_id = vendor_id_for_user(user)
        return Vendor.objects.filter(pk=vendor_id) if vendor_id else Vendor.objects.none()

    def perform_create(self, serializer):
        if self.request.user.role != "SUPER_ADMIN":
            raise PermissionDenied("Only Super Admins can create vendors.")

        serializer.save(created_by=self.request.user)


class VendorDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = VendorSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]
    http_method_names = ("get", "put", "patch", "head", "options")

    def get_queryset(self):
        user = self.request.user

        if user.role == "SUPER_ADMIN":
            return Vendor.objects.all()

        vendor_id = vendor_id_for_user(user)
        return Vendor.objects.filter(pk=vendor_id) if vendor_id else Vendor.objects.none()

    def update(self, request, *args, **kwargs):
        if request.user.role != "SUPER_ADMIN":
            raise PermissionDenied("Only Super Admins can modify vendors.")
        return super().update(request, *args, **kwargs)
