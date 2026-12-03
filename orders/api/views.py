from datetime import timedelta
import csv
import uuid

from django.db import transaction
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.utils.dateparse import parse_date
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.http import FileResponse, HttpResponse
from django.utils import timezone
from PIL import Image, UnidentifiedImageError
from rest_framework import generics
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.filters import BaseFilterBackend, SearchFilter
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from orders.models import (
    Order,
    OrderAuditLog,
    RiderDeliveryRecord,
    is_valid_order_status_transition,
)
from users.api.permissions import IsActiveUser, IsSuperAdmin, vendor_id_for_user
from users.models import User
from vendors.models import Vendor
from vendors.models import BranchDispatcherAssignment
from vendors.branch_assignments import lock_and_validate_order_branch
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
        queryset = Order.objects.filter(vendor_id=vendor_id) if vendor_id else Order.objects.none()
        if user.role == User.Role.DISPATCHER:
            queryset = queryset.filter(
                branch__status="ACTIVE",
                branch__dispatcher_assignments__dispatcher=user,
                branch__dispatcher_assignments__is_active=True,
            ).distinct()
        return queryset
    if user.role == User.Role.RIDER:
        return Order.objects.filter(rider=user)
    return Order.objects.none()


def filter_orders_by_branch_parameter(queryset, request):
    branch_id = request.query_params.get("branch_id")
    if not branch_id:
        return queryset
    try:
        branch_id = uuid.UUID(branch_id)
    except (TypeError, ValueError, AttributeError):
        raise ValidationError({"branch_id": "Provide a valid branch UUID."})
    return queryset.filter(branch_id=branch_id)


def record_order_audit(order, actor, action, previous_values=None, new_values=None):
    return OrderAuditLog.objects.create(
        order=order,
        actor=actor,
        action=action,
        previous_values=previous_values or {},
        new_values=new_values or {},
    )


class ManagementSummaryView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser, IsSuperAdmin]

    def get(self, request):
        start_date = self._parse_date(request, "start_date")
        end_date = self._parse_date(request, "end_date")
        if start_date and end_date and start_date > end_date:
            raise ValidationError({
                "end_date": "End date must be on or after start date."
            })

        orders = Order.objects.all()
        vendor_id = request.query_params.get("vendor")
        if vendor_id:
            orders = orders.filter(vendor_id=vendor_id)
        if start_date:
            orders = orders.filter(created_at__date__gte=start_date)
        if end_date:
            orders = orders.filter(created_at__date__lte=end_date)
        orders = filter_orders_by_branch_parameter(orders, request)

        order_stats = orders.aggregate(
            total_orders=Count("pk"),
            pending_orders=Count("pk", filter=Q(status=Order.Status.PENDING)),
            pending_dispatch_orders=Count(
                "pk",
                filter=Q(status__in=(
                    Order.Status.PENDING,
                    Order.Status.CONFIRMED,
                    Order.Status.PROCESSING,
                    Order.Status.READY_FOR_PICKUP,
                )),
            ),
            processing_orders=Count("pk", filter=Q(status=Order.Status.PROCESSING)),
            dispatched_orders=Count(
                "pk",
                filter=Q(
                    status__in=(
                        Order.Status.ASSIGNED,
                        Order.Status.ACCEPTED,
                        Order.Status.PICKED_UP,
                        Order.Status.IN_TRANSIT,
                    )
                ),
            ),
            delivered_orders=Count("pk", filter=Q(status=Order.Status.DELIVERED)),
            failed_orders=Count("pk", filter=Q(status=Order.Status.FAILED)),
            cancelled_orders=Count("pk", filter=Q(status=Order.Status.CANCELLED)),
        )

        vendor_queryset = Vendor.objects.all()
        if vendor_id:
            vendor_queryset = vendor_queryset.filter(pk=vendor_id)
        vendor_stats = vendor_queryset.aggregate(
            total_vendors=Count("pk"),
            active_vendors=Count("pk", filter=Q(status=Vendor.Status.ACTIVE)),
            pending_vendors=Count("pk", filter=Q(status=Vendor.Status.PENDING)),
            suspended_vendors=Count("pk", filter=Q(status=Vendor.Status.SUSPENDED)),
        )

        riders = User.objects.filter(role=User.Role.RIDER).annotate(
            active_assigned_order_count=Count(
                "assigned_orders",
                filter=Q(assigned_orders__status__in=(
                    Order.Status.ASSIGNED,
                    Order.Status.ACCEPTED,
                    Order.Status.PICKED_UP,
                    Order.Status.IN_TRANSIT,
                )),
                distinct=True,
            ),
            completed_deliveries=Count(
                "assigned_orders",
                filter=Q(
                    assigned_orders__status__in=(
                        Order.Status.DELIVERED,
                        Order.Status.FAILED,
                    ),
                    assigned_orders__completed_at__isnull=False,
                    **self._completed_date_filters(start_date, end_date),
                ),
                distinct=True,
            ),
        ).order_by("first_name", "last_name", "pk")
        rider_stats = User.objects.filter(role=User.Role.RIDER).aggregate(
            total_riders=Count("pk"),
            active_riders=Count("pk", filter=Q(is_active=True)),
            inactive_riders=Count("pk", filter=Q(is_active=False)),
        )

        vendor_order_stats = {
            entry["vendor_id"]: entry
            for entry in orders.values("vendor_id").annotate(
                total_orders=Count("pk"),
                delivered_orders=Count(
                    "pk",
                    filter=Q(status=Order.Status.DELIVERED),
                ),
                failed_orders=Count(
                    "pk",
                    filter=Q(status=Order.Status.FAILED),
                ),
            )
        }
        vendor_performance = []
        for vendor in vendor_queryset.order_by("business_name"):
            metrics = vendor_order_stats.get(vendor.pk, {})
            delivered_orders = metrics.get("delivered_orders", 0)
            failed_orders = metrics.get("failed_orders", 0)
            completed_orders = delivered_orders + failed_orders
            vendor_performance.append({
                "vendor_id": str(vendor.pk),
                "vendor_name": vendor.business_name,
                "total_orders": metrics.get("total_orders", 0),
                "delivered_orders": delivered_orders,
                "failed_orders": failed_orders,
                "success_rate": (
                    round(delivered_orders / completed_orders * 100, 1)
                    if completed_orders else None
                ),
            })

        completed_orders = Order.objects.filter(
            status__in=(Order.Status.DELIVERED, Order.Status.FAILED),
            completed_at__isnull=False,
        )
        completed_orders = filter_orders_by_branch_parameter(completed_orders, request)
        if start_date:
            completed_orders = completed_orders.filter(
                completed_at__date__gte=start_date,
            )
        if end_date:
            completed_orders = completed_orders.filter(
                completed_at__date__lte=end_date,
            )
        daily_performance = [
            {
                "date": entry["date"].isoformat(),
                "delivered_orders": entry["delivered_orders"],
                "failed_orders": entry["failed_orders"],
                "total_deliveries": (
                    entry["delivered_orders"] + entry["failed_orders"]
                ),
                "success_rate": round(
                    entry["delivered_orders"]
                    / (entry["delivered_orders"] + entry["failed_orders"])
                    * 100,
                    1,
                ),
            }
            for entry in completed_orders.annotate(
                date=TruncDate("completed_at"),
            ).values("date").annotate(
                delivered_orders=Count(
                    "pk",
                    filter=Q(status=Order.Status.DELIVERED),
                ),
                failed_orders=Count(
                    "pk",
                    filter=Q(status=Order.Status.FAILED),
                ),
            ).order_by("date")
        ]

        active_orders = Order.objects.filter(
            rider__isnull=False,
            status__in=(
                Order.Status.ASSIGNED,
                Order.Status.ACCEPTED,
                Order.Status.PICKED_UP,
                Order.Status.IN_TRANSIT,
            ),
        ).select_related("rider", "vendor").order_by("-updated_at", "-pk")
        active_orders = filter_orders_by_branch_parameter(active_orders, request)
        rider_assignments = {}
        rider_vendors = {}
        for order in active_orders:
            rider_assignments.setdefault(order.rider_id, order)
            activity = rider_vendors.setdefault(order.rider_id, {})
            activity[order.vendor_id] = {
                "vendor_id": str(order.vendor_id),
                "vendor_name": order.vendor.business_name,
                "assigned_orders": activity.get(
                    order.vendor_id,
                    {"assigned_orders": 0},
                )["assigned_orders"] + 1,
            }

        status_labels = dict(Order.Status.choices)
        rider_performance = [
            {
                "rider_id": str(rider.pk),
                "rider_name": f"{rider.first_name} {rider.last_name}".strip(),
                "is_active": rider.is_active,
                "assigned_orders": rider.active_assigned_order_count,
                "completed_deliveries": rider.completed_deliveries,
                "current_delivery_progress": (
                    {
                        "order_number": rider_assignments[rider.pk].order_number,
                        "status": rider_assignments[rider.pk].status,
                        "status_label": status_labels[
                            rider_assignments[rider.pk].status
                        ],
                    }
                    if rider.pk in rider_assignments else None
                ),
                "vendor_activity": sorted(
                    rider_vendors.get(rider.pk, {}).values(),
                    key=lambda activity: activity["vendor_name"].lower(),
                ),
            }
            for rider in riders
        ]

        unassigned_ready_orders = filter_orders_by_branch_parameter(Order.objects.filter(
            status=Order.Status.READY_FOR_PICKUP,
            rider__isnull=True,
        ), request).count()
        in_progress_deliveries = filter_orders_by_branch_parameter(Order.objects.filter(
            status__in=(
                Order.Status.ASSIGNED,
                Order.Status.ACCEPTED,
                Order.Status.PICKED_UP,
                Order.Status.IN_TRANSIT,
            ),
        ), request).count()
        operations_health = {
            "unassigned_ready_orders": unassigned_ready_orders,
            "in_progress_deliveries": in_progress_deliveries,
            "status": "attention" if unassigned_ready_orders else "operational",
        }

        return Response({
            **order_stats,
            **vendor_stats,
            **rider_stats,
            "vendor_performance": vendor_performance,
            "daily_performance": daily_performance,
            "rider_performance": rider_performance,
            "operations_health": operations_health,
        })

    @staticmethod
    def _parse_date(request, parameter):
        value = request.query_params.get(parameter)
        if value is None:
            return None
        parsed_date = parse_date(value)
        if parsed_date is None:
            raise ValidationError({
                parameter: "Enter a valid date in YYYY-MM-DD format."
            })
        return parsed_date

    @staticmethod
    def _completed_date_filters(start_date, end_date):
        filters = {}
        if start_date:
            filters["assigned_orders__completed_at__date__gte"] = start_date
        if end_date:
            filters["assigned_orders__completed_at__date__lte"] = end_date
        return filters


class VendorDashboardSummaryView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get(self, request):
        user = request.user
        if user.role not in (User.Role.VENDOR_ADMIN, User.Role.DISPATCHER):
            raise PermissionDenied("Your account cannot view vendor operations.")
        vendor_id = vendor_id_for_user(user)
        if vendor_id is None:
            raise PermissionDenied("Your vendor account is not active.")

        start_date = ManagementSummaryView._parse_date(request, "start_date")
        end_date = ManagementSummaryView._parse_date(request, "end_date")
        if start_date and end_date and start_date > end_date:
            raise ValidationError({
                "end_date": "End date must be on or after start date."
            })

        orders = orders_visible_to(user).filter(vendor_id=vendor_id)
        orders = filter_orders_by_branch_parameter(orders, request)
        if start_date:
            orders = orders.filter(created_at__date__gte=start_date)
        if end_date:
            orders = orders.filter(created_at__date__lte=end_date)

        stats = orders.aggregate(
            total_orders=Count("pk"),
            pending_dispatch=Count(
                "pk",
                filter=Q(status__in=(
                    Order.Status.PENDING,
                    Order.Status.CONFIRMED,
                    Order.Status.PROCESSING,
                    Order.Status.READY_FOR_PICKUP,
                )),
            ),
            out_for_delivery=Count(
                "pk",
                filter=Q(status__in=(
                    Order.Status.ASSIGNED,
                    Order.Status.ACCEPTED,
                    Order.Status.PICKED_UP,
                    Order.Status.IN_TRANSIT,
                )),
            ),
            delivered=Count("pk", filter=Q(status=Order.Status.DELIVERED)),
            failed=Count("pk", filter=Q(status=Order.Status.FAILED)),
            dispatched=Count(
                "pk",
                filter=Q(status__in=(
                    Order.Status.ASSIGNED,
                    Order.Status.ACCEPTED,
                    Order.Status.PICKED_UP,
                    Order.Status.IN_TRANSIT,
                )),
            ),
            on_the_way=Count("pk", filter=Q(status=Order.Status.IN_TRANSIT)),
            delivery_pending=Count(
                "pk",
                filter=Q(status=Order.Status.READY_FOR_PICKUP),
            ),
        )
        source_breakdown = [
            {"source": entry["source"], "count": entry["count"]}
            for entry in orders.values("source").annotate(count=Count("pk"))
            .order_by("source")
        ]
        daily = {}
        for entry in orders.annotate(day=TruncDate("created_at")).values("day").annotate(
            total=Count("pk"),
            delivered=Count("pk", filter=Q(status=Order.Status.DELIVERED)),
            failed=Count("pk", filter=Q(status=Order.Status.FAILED)),
        ).order_by("day"):
            daily[entry["day"].isoformat()] = {
                "date": entry["day"].isoformat(),
                "total_orders": entry["total"],
                "delivered_orders": entry["delivered"],
                "failed_orders": entry["failed"],
            }

        active_orders = orders.filter(
            rider__is_active=True,
            rider__role=User.Role.RIDER,
            status__in=(
                Order.Status.ASSIGNED,
                Order.Status.ACCEPTED,
                Order.Status.PICKED_UP,
                Order.Status.IN_TRANSIT,
            ),
        ).values(
            "rider_id",
            "rider__first_name",
            "rider__last_name",
            "rider__is_available",
        ).annotate(
            assigned_orders=Count("pk")
        ).order_by("rider__first_name", "rider__last_name")
        riders = [
            {
                "id": str(entry["rider_id"]),
                "name": f'{entry["rider__first_name"]} {entry["rider__last_name"]}'.strip(),
                "status": "ACTIVE",
                "is_available": entry["rider__is_available"],
                "assigned_orders": entry["assigned_orders"],
            }
            for entry in active_orders
        ]

        recent_orders = orders.select_related("vendor", "rider").order_by(
            "-created_at"
        )[:10]
        vendor = Vendor.objects.get(pk=vendor_id)
        return Response({
            "vendor": {
                "id": str(vendor.pk),
                "business_name": vendor.business_name,
                "status": vendor.status,
            },
            **stats,
            "success_rate": (
                round(stats["delivered"] / (stats["delivered"] + stats["failed"]) * 100, 1)
                if stats["delivered"] + stats["failed"] else None
            ),
            "source_breakdown": source_breakdown,
            "daily_performance": list(daily.values()),
            "delivery_progress": {
                "dispatched": stats["dispatched"],
                "on_the_way": stats["on_the_way"],
                "pending": stats["delivery_pending"],
            },
            "active_riders": riders,
            "recent_orders": OrderSerializer(
                recent_orders,
                many=True,
                context={"request": request},
            ).data,
        })


class OrderListCreateView(generics.ListCreateAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated, IsActiveUser]
    filter_backends = [SearchFilter, OrderChoiceFilterBackend]
    search_fields = (
        "order_number",
        "external_order_id",
        "customer_name",
        "customer_phone",
        "customer_email",
        "delivery_address",
        "delivery_area",
        "vendor__business_name",
    )

    def get_queryset(self):
        queryset = orders_visible_to(self.request.user)
        vendor_id = self.request.query_params.get("vendor")
        if vendor_id and self.request.user.role == User.Role.SUPER_ADMIN:
            queryset = queryset.filter(vendor_id=vendor_id)
        queryset = filter_orders_by_branch_parameter(queryset, self.request)
        for key, lookup in (
            ("start_date", "created_at__date__gte"),
            ("end_date", "created_at__date__lte"),
        ):
            value = self.request.query_params.get(key)
            if value:
                date_value = parse_date(value)
                if date_value is None:
                    raise ValidationError({key: "Use an ISO date in YYYY-MM-DD format."})
                queryset = queryset.filter(**{lookup: date_value})
        return queryset

    def perform_create(self, serializer):
        user = self.request.user
        if user.role not in VENDOR_ORDER_ROLES:
            raise PermissionDenied("Your account cannot create orders.")
        with transaction.atomic():
            try:
                lock_and_validate_order_branch(
                    user_id=user.pk,
                    branch_id=serializer.validated_data["branch"].pk,
                    vendor_id=serializer.validated_data["vendor"].pk,
                )
            except DjangoValidationError as error:
                raise ValidationError(error.messages[0]) from error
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


class OrderActivityView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get(self, request, pk):
        if request.user.role not in (
            User.Role.SUPER_ADMIN,
            User.Role.VENDOR_ADMIN,
            User.Role.DISPATCHER,
            User.Role.RIDER,
        ):
            raise PermissionDenied("Your account cannot view order activity.")
        order = get_object_or_404(orders_visible_to(request.user), pk=pk)
        entries = order.audit_logs.select_related("actor").order_by("created_at")
        return Response([
            {
                "id": entry.pk,
                "action": entry.action,
                "actor": (
                    f"{entry.actor.first_name} {entry.actor.last_name}".strip()
                    if entry.actor else None
                ),
                "previous_values": entry.previous_values,
                "new_values": entry.new_values,
                "created_at": entry.created_at,
            }
            for entry in entries
        ])


class OrderCancellationView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def post(self, request, pk):
        if request.user.role not in VENDOR_ORDER_ROLES:
            raise PermissionDenied("Your account cannot cancel orders.")
        with transaction.atomic():
            order = get_object_or_404(
                orders_visible_to(request.user).select_for_update(),
                pk=pk,
            )
            if not is_valid_order_status_transition(
                order.status,
                Order.Status.CANCELLED,
            ):
                raise ValidationError("This order can no longer be cancelled.")
            previous = {"status": order.status}
            update_fields = ["status", "updated_at"]
            if order.rider_id is not None:
                previous["rider_id"] = str(order.rider_id)
                order.rider = None
                update_fields.append("rider")
            order.status = Order.Status.CANCELLED
            order.save(update_fields=tuple(update_fields))
            record_order_audit(
                order,
                request.user,
                OrderAuditLog.Action.CANCELLED,
                previous_values=previous,
                new_values={
                    "status": order.status,
                    "rider_id": str(order.rider_id) if order.rider_id else None,
                },
            )
        return Response(OrderSerializer(order, context={"request": request}).data)


class OrderFulfilmentView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def post(self, request, pk):
        if request.user.role not in VENDOR_ORDER_ROLES:
            raise PermissionDenied("Your account cannot send orders for fulfilment.")
        with transaction.atomic():
            order = get_object_or_404(
                orders_visible_to(request.user).select_for_update(),
                pk=pk,
            )
            if not is_valid_order_status_transition(
                order.status,
                Order.Status.READY_FOR_PICKUP,
            ):
                raise ValidationError(
                    "This order is not ready to be sent for fulfilment."
                )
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
        with transaction.atomic():
            order = get_object_or_404(
                Order.objects.select_for_update(),
                pk=pk,
            )
            if not is_valid_order_status_transition(
                order.status,
                Order.Status.ASSIGNED,
            ):
                raise ValidationError(
                    "Riders can only be assigned to orders ready for pickup."
                )
            serializer = RiderAssignmentSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            rider = serializer.validated_data["rider"]
            previous = {
                "rider_id": str(order.rider_id) if order.rider_id else None,
                "status": order.status,
            }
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
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def post(self, request, pk):
        if request.user.role != User.Role.RIDER:
            raise PermissionDenied("Only riders can update delivery progress.")
        with transaction.atomic():
            order = get_object_or_404(
                Order.objects.select_for_update().filter(rider=request.user),
                pk=pk,
            )
            serializer = DeliveryUpdateSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            values = serializer.validated_data
            new_status = values["status"]
            if (
                order.status == new_status
                and new_status in (Order.Status.DELIVERED, Order.Status.FAILED)
                and hasattr(order, "rider_delivery_record")
            ):
                return Response(
                    OrderSerializer(order, context={"request": request}).data
                )
            if not is_valid_order_status_transition(order.status, new_status):
                raise ValidationError(
                    "The requested delivery status is not a valid next step."
                )
            previous = {
                "status": order.status,
                "delivery_outcome": order.delivery_outcome,
                "delivery_notes": order.delivery_notes,
            }
            order.status = new_status
            order.delivery_notes = values.get(
                "comments",
                values.get("delivery_notes", order.delivery_notes),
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
            if new_status in (Order.Status.DELIVERED, Order.Status.FAILED):
                RiderDeliveryRecord.objects.create(
                    order=order,
                    rider=request.user,
                    outcome=(
                        RiderDeliveryRecord.Outcome.DELIVERED
                        if new_status == Order.Status.DELIVERED
                        else RiderDeliveryRecord.Outcome.FAILED
                    ),
                    failure_reason=values.get("failure_reason", ""),
                    customer_name=values.get("customer_name", "").strip(),
                    comments=values.get("comments", "").strip(),
                    photo=values.get("photo"),
                    latitude=values.get("latitude"),
                    longitude=values.get("longitude"),
                    confirmed_at=timezone.now(),
                )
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


class RiderDeliveryRecordView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get(self, request, pk):
        if request.user.role != User.Role.RIDER:
            raise PermissionDenied("Only riders can view their delivery proof.")
        record = get_object_or_404(
            RiderDeliveryRecord.objects.select_related("order"),
            order_id=pk,
            rider=request.user,
        )
        return Response({
            "id": str(record.pk),
            "order": str(record.order_id),
            "outcome": record.outcome,
            "failure_reason": record.failure_reason or None,
            "customer_name": record.customer_name,
            "comments": record.comments,
            "photo_url": (
                request.build_absolute_uri(
                    reverse("rider-delivery-photo", kwargs={"pk": record.order_id})
                )
                if record.photo else None
            ),
            "latitude": record.latitude,
            "longitude": record.longitude,
            "confirmed_at": record.confirmed_at,
        })


class RiderDeliveryPhotoView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser]

    def get(self, request, pk):
        if request.user.role != User.Role.RIDER:
            raise PermissionDenied("Only riders can access their delivery proof.")
        record = get_object_or_404(
            RiderDeliveryRecord.objects.select_related("order"),
            order_id=pk,
            rider=request.user,
        )
        if not record.photo:
            raise ValidationError("This delivery does not have a proof photograph.")
        photo_file = record.photo.open("rb")
        try:
            with Image.open(photo_file) as image:
                content_type = Image.MIME.get(image.format)
        except (UnidentifiedImageError, OSError):
            content_type = None
        photo_file.seek(0)
        if not content_type or not content_type.startswith("image/"):
            content_type = "application/octet-stream"
        response = FileResponse(
            photo_file,
            content_type=content_type,
        )
        response["Cache-Control"] = "private, no-store, max-age=0"
        response["Pragma"] = "no-cache"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class OrderAuditLogView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser, IsSuperAdmin]

    def get(self, request):
        entries = OrderAuditLog.objects.select_related("actor", "order").all()[:500]
        return Response([
            {
                "id": str(entry.pk),
                "order_number": entry.order.order_number,
                "actor": (
                    f"{entry.actor.first_name} {entry.actor.last_name}".strip()
                    if entry.actor else None
                ),
                "action": entry.action,
                "previous_values": entry.previous_values,
                "new_values": entry.new_values,
                "created_at": entry.created_at,
            }
            for entry in entries
        ])


class RiderPerformanceView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser, IsSuperAdmin]

    def get(self, request):
        rider_id = request.query_params.get("rider")
        vendor_id = request.query_params.get("vendor")
        status_value = request.query_params.get("status")
        start_date = self._parse_date(request, "start_date")
        end_date = self._parse_date(request, "end_date")

        riders = User.objects.filter(role=User.Role.RIDER)
        if rider_id:
            riders = riders.filter(pk=rider_id)

        queryset = Order.objects.all()
        queryset = filter_orders_by_branch_parameter(queryset, request)
        if vendor_id:
            queryset = queryset.filter(vendor_id=vendor_id)
        if status_value:
            if status_value not in {choice[0] for choice in Order.Status.choices}:
                raise ValidationError({"status": "Unsupported filter value."})
            queryset = queryset.filter(status=status_value)
        if start_date:
            queryset = queryset.filter(created_at__date__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__date__lte=end_date)

        results = []
        for rider in riders.order_by("first_name", "last_name", "pk"):
            rider_orders = queryset.filter(rider=rider)
            assigned = rider_orders.count()
            completed = rider_orders.filter(status__in=(Order.Status.DELIVERED, Order.Status.FAILED)).count()
            delivered = rider_orders.filter(status=Order.Status.DELIVERED).count()
            failed = rider_orders.filter(status=Order.Status.FAILED).count()
            pending = rider_orders.exclude(status__in=(
                Order.Status.DELIVERED,
                Order.Status.FAILED,
                Order.Status.CANCELLED,
            )).count()
            vendor_breakdown = [
                {
                    "vendor_id": str(entry["vendor_id"]),
                    "vendor_name": Vendor.objects.filter(pk=entry["vendor_id"]).values_list("business_name", flat=True).first(),
                    "assigned_orders": entry["assigned_orders"],
                }
                for entry in rider_orders.values("vendor_id").annotate(assigned_orders=Count("pk")).order_by("vendor_id")
            ]
            history = rider_orders.order_by("-created_at")[:500]
            results.append({
                "rider_id": str(rider.pk),
                "rider_name": f"{rider.first_name} {rider.last_name}".strip(),
                "is_active": rider.is_active,
                "total_assigned_orders": assigned,
                "completed_orders": completed,
                "failed_orders": failed,
                "pending_orders": pending,
                "delivered_orders": delivered,
                "success_rate": round(delivered / completed * 100, 1) if completed else None,
                "failure_rate": round(failed / completed * 100, 1) if completed else None,
                "vendor_breakdown": vendor_breakdown,
                "history": [
                    {
                        "id": str(order.pk),
                        "order_number": order.order_number,
                        "vendor_name": order.vendor.business_name,
                        "status": order.status,
                        "delivery_outcome": order.delivery_outcome,
                        "completed_at": order.completed_at,
                        "created_at": order.created_at,
                    }
                    for order in history
                ],
            })
        return Response(results)

    @staticmethod
    def _parse_date(request, name):
        value = request.query_params.get(name)
        if not value:
            return None
        parsed = parse_date(value)
        if parsed is None:
            raise ValidationError({name: "Use an ISO date in YYYY-MM-DD format."})
        return parsed


class ReportExportView(APIView):
    permission_classes = [IsAuthenticated, IsActiveUser, IsSuperAdmin]

    def get(self, request):
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        vendor_id = request.query_params.get("vendor")
        queryset = Order.objects.select_related("vendor", "rider")
        queryset = filter_orders_by_branch_parameter(queryset, request)
        if start_date:
            queryset = queryset.filter(created_at__date__gte=parse_date(start_date))
        if end_date:
            queryset = queryset.filter(created_at__date__lte=parse_date(end_date))
        if vendor_id:
            queryset = queryset.filter(vendor_id=vendor_id)

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="easybox-orders-report.csv"'
        def safe_csv(value):
            text = str(value)
            if text.startswith(("=", "+", "-", "@", "\t", "\r")):
                return "'" + text
            return text

        writer = csv.writer(response)
        writer.writerow(["Order number",  "Vendor", "Status", "Rider", "Customer", "Phone", "Amount", "Payment", "Created", "Completed"])
        for order in queryset.order_by("-created_at"):
            writer.writerow([
                safe_csv(order.order_number),
                safe_csv(order.vendor.business_name),
                safe_csv(order.status),
                safe_csv(f"{order.rider.first_name} {order.rider.last_name}" if order.rider else ""),
                safe_csv(order.customer_name),
                safe_csv(order.customer_phone),
                order.total_amount,
                order.payment_status,
                order.created_at.isoformat(),
                order.completed_at.isoformat() if order.completed_at else "",
            ])
        return response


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

        days = self.request.query_params.get("days", "7")
        try:
            days = int(days)
        except (TypeError, ValueError) as error:
            raise ValidationError({"days": "Use a whole number from 1 to 30."}) from error
        if days < 1 or days > 30:
            raise ValidationError({"days": "Use a whole number from 1 to 30."})

        queryset = Order.objects.filter(
            completed_at__isnull=False,
            completed_at__gte=timezone.now() - timedelta(days=days),
            completed_at__lte=timezone.now(),
            status__in=(Order.Status.DELIVERED, Order.Status.FAILED),
        )
        if rider_id:
            queryset = queryset.filter(rider_id=rider_id)
        vendor_name = self.request.query_params.get("vendor")
        if vendor_name:
            queryset = queryset.filter(vendor__business_name=vendor_name)
        status_value = self.request.query_params.get("status")
        if status_value:
            if status_value not in (Order.Status.DELIVERED, Order.Status.FAILED):
                raise ValidationError({"status": "Use DELIVERED or FAILED."})
            queryset = queryset.filter(status=status_value)
        return queryset
