from django.conf import settings
from django.db import models
from django.utils import timezone


class PlayTable(models.Model):
    class Kind(models.TextChoices):
        TABLE = "table", "Table"
        PRIVATE_ROOM = "private_room", "Private room"

    name = models.CharField(max_length=50, unique=True)
    kind = models.CharField(
        max_length=20,
        choices=Kind.choices,
        default=Kind.TABLE,
    )
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name

    def current_price(self, price_type):
        row = self.prices.filter(price_type=price_type).first()
        return row.amount if row else None


class Price(models.Model):
    class PriceType(models.TextChoices):
        SINGLE_FRAME = "single_frame", "Single frame"
        DOUBLE_FRAME = "double_frame", "Double frame"
        CENTURY_PER_MINUTE = "century_per_minute", "Century per minute"
        PER_HOUR = "per_hour", "Per hour"

    table = models.ForeignKey(
        PlayTable, on_delete=models.PROTECT, related_name="prices"
    )
    price_type = models.CharField(max_length=30, choices=PriceType.choices)
    amount = models.PositiveIntegerField()
    effective_from = models.DateTimeField(default=timezone.now)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-effective_from", "-id"]

    def __str__(self):
        return f"{self.table} - {self.get_price_type_display()}: Rs. {self.amount}"
