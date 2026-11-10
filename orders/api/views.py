from datetime import timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.filters import BaseFilterBackend, SearchFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from orders.models import Order, OrderAuditLog
from users.api.permissions import IsActiveUser, vendor_id_for_user
from users.models import User
from .serializers import (
    DeliveryUpdateSerializer,
    OrderHistorySerializer,
    OrderSerializer,
    RiderAssignmentSerializer,
)

VENDOR_ORDER_ROLES = (User.Role.SUPER_ADMIN, User.Role.VENDOR_ADMIN, User.Role.DISPATCHER)


class OrderChoiceFilterBackend(BaseFilterBackend):
    fields = {
        "status": Order.Status.choices,
        "source": Order.Source.choices,
        "payment_method": Order.PaymentMethod.choices,
    }

    def filter_queryset(self, request, queryset, view):
        for field, choices in self.fields.items():
            value = request.query_params.get(field)
            if value is None:
                continue
            if value not in {choice[0] for choice in choices}:
                raise ValidationError({field: "Unsupported filter value."})
            queryset = queryset.filter(**{field: value})
        return queryset


def orders_visible_to(user):
    if user.role == User.Role.SUPER_ADMIN:
        return Order.objects.all()
    if user.role in (User.Role.VENDOR_ADMIN, User.Role.DISPATCHER):
        vendor_id = vendor_id_for_user(user)
        return Order.objects.filter(vendor_id=vendor_id) if vendor_id else Order.objects.none()
    if user.role == User.Role.RIDER:
        return Order.objects.filter(rider=user)
    return Order.objects.none()


def record_order_audit(order, actor, action, previous_values=None, new_values=None):
    return OrderAuditLog.objects.create(
        order=order,
        actor=actor,
        action=action,
        previous_values=previous_values or {},
        new_values=new_values or {},
    )


class OrderListCreateView(generics.ListCreateAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]
    filter_backends = [SearchFilter, OrderChoiceFilterBackend]
    search_fields = (
        "order_number",
        "customer_name",
        "customer_phone",
        "customer_email",
        "delivery_address",
        "delivery_area",
        "vendor__business_name",
    )

    def get_queryset(self):
        return orders_visible_to(self.request.user)

    def perform_create(self, serializer):
        user = self.request.user
        if user.role not in VENDOR_ORDER_ROLES:
            raise PermissionDenied("Your account cannot create orders.")
        with transaction.atomic():
            order = serializer.save(created_by=user)
            record_order_audit(
                order,
                user,
                OrderAuditLog.Action.CREATED,
                new_values={
                    "order_number": order.order_number,
                    "vendor_id": str(order.vendor_id),
                    "status": order.status,
                    "source": order.source,
                },
            )


class OrderDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]
    http_method_names = ("get", "put", "patch", "head", "options")

    def get_queryset(self):
        return orders_visible_to(self.request.user)

    def update(self, request, **kwargs):
        if request.user.role not in VENDOR_ORDER_ROLES:
            raise PermissionDenied("Your account cannot modify orders.")
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        previous = {
            field: str(getattr(instance, field))
            for field in serializer.validated_data
        }
        with transaction.atomic():
            order = serializer.save()
            current = {
                field: str(getattr(order, field))
                for field in serializer.validated_data
            }
            if previous != current:
                record_order_audit(
                    order,
                    request.user,
                    OrderAuditLog.Action.EDITED,
                    previous_values=previous,
                    new_values=current,
                )
        return Response(serializer.data)


class OrderCancellationView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def post(self, request, pk):
        if request.user.role not in VENDOR_ORDER_ROLES:
            raise PermissionDenied("Your account cannot cancel orders.")
        order = get_object_or_404(orders_visible_to(request.user), pk=pk)
        if order.status in (
            Order.Status.DELIVERED,
            Order.Status.FAILED,
            Order.Status.CANCELLED,
        ):
            raise ValidationError("This order can no longer be cancelled.")
        with transaction.atomic():
            previous = {"status": order.status}
            order.status = Order.Status.CANCELLED
            order.save(update_fields=("status", "updated_at"))
            record_order_audit(
                order,
                request.user,
                OrderAuditLog.Action.CANCELLED,
                previous_values=previous,
                new_values={"status": order.status},
            )
        return Response(OrderSerializer(order, context={"request": request}).data)


class OrderFulfilmentView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def post(self, request, pk):
        if request.user.role not in VENDOR_ORDER_ROLES:
            raise PermissionDenied("Your account cannot send orders for fulfilment.")
        order = get_object_or_404(orders_visible_to(request.user), pk=pk)
        if order.status not in (
            Order.Status.PENDING,
            Order.Status.CONFIRMED,
            Order.Status.PROCESSING,
        ):
            raise ValidationError("This order is not ready to be sent for fulfilment.")
        with transaction.atomic():
            previous = {"status": order.status}
            order.status = Order.Status.READY_FOR_PICKUP
            order.save(update_fields=("status", "updated_at"))
            record_order_audit(
                order,
                request.user,
                OrderAuditLog.Action.FULFILMENT_SENT,
                previous_values=previous,
                new_values={"status": order.status},
            )
        return Response(OrderSerializer(order, context={"request": request}).data)


class RiderAssignmentView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def post(self, request, pk):
        if request.user.role != User.Role.SUPER_ADMIN:
            raise PermissionDenied("Only Super Admins can assign riders.")
        order = get_object_or_404(Order.objects.all(), pk=pk)
        if order.status in (
            Order.Status.DELIVERED,
            Order.Status.FAILED,
            Order.Status.CANCELLED,
        ):
            raise ValidationError("A completed or cancelled order cannot be assigned.")
        serializer = RiderAssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rider = serializer.validated_data["rider"]

        with transaction.atomic():
            previous = {"rider_id": str(order.rider_id) if order.rider_id else None,
                        "status": order.status}
            order.rider = rider
            order.status = Order.Status.ASSIGNED
            order.delivery_outcome = None
            order.completed_at = None
            order.save(
                update_fields=(
                    "rider",
                    "status",
                    "delivery_outcome",
                    "completed_at",
                    "updated_at",
                )
            )
            record_order_audit(
                order,
                request.user,
                OrderAuditLog.Action.RIDER_ASSIGNED,
                previous_values=previous,
                new_values={
                    "rider_id": str(rider.pk),
                    "status": order.status,
                },
            )
        return Response(OrderSerializer(order, context={"request": request}).data)


class RiderDeliveryUpdateView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def post(self, request, pk):
        if request.user.role != User.Role.RIDER:
            raise PermissionDenied("Only riders can update delivery progress.")
        order = get_object_or_404(
            Order.objects.filter(rider=request.user),
            pk=pk,
        )
        serializer = DeliveryUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data["status"]
        allowed_transitions = {
            Order.Status.ASSIGNED: {Order.Status.PICKED_UP},
            Order.Status.PICKED_UP: {Order.Status.IN_TRANSIT},
            Order.Status.IN_TRANSIT: {Order.Status.DELIVERED, Order.Status.FAILED},
        }
        if new_status not in allowed_transitions.get(order.status, set()):
            raise ValidationError(
                "The requested delivery status is not a valid next step."
            )

        with transaction.atomic():
            previous = {
                "status": order.status,
                "delivery_outcome": order.delivery_outcome,
                "delivery_notes": order.delivery_notes,
            }
            order.status = new_status
            order.delivery_notes = serializer.validated_data.get(
                "delivery_notes",
                order.delivery_notes,
            )
            update_fields = ["status", "delivery_notes", "updated_at"]
            if new_status == Order.Status.DELIVERED:
                order.delivery_outcome = Order.DeliveryOutcome.SUCCESSFUL
                order.completed_at = timezone.now()
                update_fields.extend(("delivery_outcome", "completed_at"))
            elif new_status == Order.Status.FAILED:
                order.delivery_outcome = Order.DeliveryOutcome.UNSUCCESSFUL
                order.completed_at = timezone.now()
                update_fields.extend(("delivery_outcome", "completed_at"))
            order.save(update_fields=tuple(update_fields))
            record_order_audit(
                order,
                request.user,
                OrderAuditLog.Action.DELIVERY_UPDATED,
                previous_values=previous,
                new_values={
                    "status": order.status,
                    "delivery_outcome": order.delivery_outcome,
                    "delivery_notes": order.delivery_notes,
                },
            )
        return Response(OrderSerializer(order, context={"request": request}).data)


class RiderDeliveryHistoryView(generics.ListAPIView):
    serializer_class = OrderHistorySerializer
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get_queryset(self):
        user = self.request.user
        if user.role == User.Role.RIDER:
            rider_id = user.pk
        elif user.role == User.Role.SUPER_ADMIN:
            rider_id = self.request.query_params.get("rider")
        else:
            raise PermissionDenied("Your account cannot view rider history.")

        queryset = Order.objects.filter(
            completed_at__isnull=False,
            completed_at__gte=timezone.now() - timedelta(days=7),
            completed_at__lte=timezone.now(),
            status__in=(Order.Status.DELIVERED, Order.Status.FAILED),
        )
        if rider_id:
            queryset = queryset.filter(rider_id=rider_id)
        return queryset
