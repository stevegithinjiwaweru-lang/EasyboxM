
import uuid

from django.conf import settings
from django.db import models


class Order(models.Model):

    class Source(models.TextChoices):
        MANUAL = "MANUAL", "Manual"
        WHATSAPP = "WHATSAPP", "WhatsApp"
        SHOPIFY = "SHOPIFY", "Shopify"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        PROCESSING = "PROCESSING", "Processing"
        READY_FOR_PICKUP = "READY_FOR_PICKUP", "Ready for Pickup"
        ASSIGNED = "ASSIGNED", "Assigned to Rider"
        PICKED_UP = "PICKED_UP", "Picked Up"
        IN_TRANSIT = "IN_TRANSIT", "In Transit"
        DELIVERED = "DELIVERED", "Delivered"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"

    class PaymentMethod(models.TextChoices):
        COD = "COD", "Cash on Delivery"
        MPESA = "MPESA", "M-Pesa"

    class PaymentStatus(models.TextChoices):
        UNPAID = "UNPAID", "Unpaid"
        PENDING = "PENDING", "Pending"
        PAID = "PAID", "Paid"
        PARTIAL = "PARTIAL", "Partially Paid"
        REFUNDED = "REFUNDED", "Refunded"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    order_number = models.CharField(
        max_length=30,
        unique=True,
        editable=False
    )

    vendor = models.ForeignKey(
        "vendors.Vendor",
        on_delete=models.PROTECT,
        related_name="orders"
    )

    source = models.CharField(
        max_length=20,
        choices=Source.choices,
        default=Source.MANUAL
    )

    external_order_id = models.CharField(
        max_length=100,
        blank=True
    )

    customer_name = models.CharField(max_length=255)
    customer_phone = models.CharField(max_length=20)

    customer_email = models.EmailField(blank=True)

    delivery_address = models.TextField()
    delivery_area = models.CharField(max_length=255)
    store_collection_point = models.CharField(max_length=255, blank=True, null=True)

    delivery_instructions = models.TextField(blank=True)
    delivery_notes = models.TextField(blank=True, null=True)

    rider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_orders"
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING
    )

    class DeliveryOutcome(models.TextChoices):
        SUCCESSFUL = "SUCCESSFUL", "Successful"
        UNSUCCESSFUL = "UNSUCCESSFUL", "Unsuccessful"

    delivery_outcome = models.CharField(
        max_length=20,
        choices=DeliveryOutcome.choices,
        null=True,
        blank=True,
    )
    completed_at = models.DateTimeField(null=True, blank=True)

    payment_method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.MPESA
    )

    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID
    )

    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    delivery_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    notes = models.TextField(blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_orders"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = (
                f"EBX-{uuid.uuid4().hex[:12].upper()}"
            )
        super().save(*args, **kwargs)

    def __str__(self):
        return self.order_number


class OrderAuditLog(models.Model):
    class Action(models.TextChoices):
        CREATED = "CREATED", "Created"
        EDITED = "EDITED", "Edited"
        CANCELLED = "CANCELLED", "Cancelled"
        FULFILMENT_SENT = "FULFILMENT_SENT", "Sent for fulfilment"
        RIDER_ASSIGNED = "RIDER_ASSIGNED", "Rider assigned"
        DELIVERY_UPDATED = "DELIVERY_UPDATED", "Delivery updated"

    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="audit_logs",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="order_audit_logs",
    )
    action = models.CharField(max_length=30, choices=Action.choices)
    previous_values = models.JSONField(default=dict, blank=True)
    new_values = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.order.order_number}: {self.action}"
