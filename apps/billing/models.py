from django.conf import settings
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from apps.customers.models import Customer
from apps.play.models import FramePlayer, TableDay


class Bill(models.Model):
    class Status(models.TextChoices):
        UNPAID = "unpaid", "Unpaid"
        PAID = "paid", "Paid"

    table_day = models.ForeignKey(
        TableDay, on_delete=models.PROTECT, related_name="bills"
    )
    customer = models.ForeignKey(
        Customer, null=True, blank=True,
        on_delete=models.PROTECT, related_name="bills",
    )
    name = models.CharField(max_length=100)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.UNPAID
    )
    subtotal = models.PositiveIntegerField(default=0)
    discount_amount = models.PositiveIntegerField(default=0)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.name} - {self.table_day.table} - Rs. {self.subtotal}"

    @property
    def final_amount(self):
        return max(0, self.subtotal - self.discount_amount)

    @property
    def paid_total(self):
        return self.payments.aggregate(t=Sum("amount"))["t"] or 0

    @property
    def balance(self):
        return max(0, self.final_amount - self.paid_total)


class BillLine(models.Model):
    bill = models.ForeignKey(
        Bill, on_delete=models.PROTECT, related_name="lines"
    )
    frame_player = models.OneToOneField(
        FramePlayer, on_delete=models.PROTECT, related_name="bill_line"
    )
    description = models.CharField(max_length=200)
    minutes = models.PositiveIntegerField(default=0)
    amount = models.PositiveIntegerField()

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.description}: Rs. {self.amount}"


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = "cash", "Cash"
        BANK = "bank_transfer", "Bank transfer"
        JAZZCASH = "jazzcash", "JazzCash"
        EASYPAISA = "easypaisa", "Easypaisa"
        RAAST = "raast", "Raast"
        OTHER = "other", "Other online"

    bill = models.ForeignKey(
        Bill, on_delete=models.PROTECT, related_name="payments"
    )
    method = models.CharField(max_length=20, choices=Method.choices)
    amount = models.PositiveIntegerField()
    sender_number = models.CharField(max_length=30, blank=True)
    received_at = models.DateTimeField(default=timezone.now)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )

    class Meta:
        ordering = ["received_at", "id"]

    def __str__(self):
        return f"{self.get_method_display()}: Rs. {self.amount}"


class Discount(models.Model):
    bill = models.ForeignKey(
        Bill, on_delete=models.PROTECT, related_name="discounts"
    )
    amount = models.PositiveIntegerField()
    reason = models.CharField(max_length=200, blank=True)
    given_at = models.DateTimeField(default=timezone.now)
    given_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    is_over_limit = models.BooleanField(default=False)

    class Meta:
        ordering = ["-given_at", "-id"]

    def __str__(self):
        return f"Discount Rs. {self.amount} on {self.bill}"
