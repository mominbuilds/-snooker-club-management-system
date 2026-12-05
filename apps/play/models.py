from django.conf import settings
from django.db import models

from apps.customers.models import Customer
from apps.tables.models import PlayTable


class TableDay(models.Model):
    """One opening of a table (opened by the first frame, closed by staff)."""
    table = models.ForeignKey(
        PlayTable, on_delete=models.PROTECT, related_name="days"
    )
    opened_at = models.DateTimeField()
    closed_at = models.DateTimeField(null=True, blank=True)
    opened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )

    class Meta:
        ordering = ["-opened_at"]

    def __str__(self):
        return f"{self.table} opened {self.opened_at:%Y-%m-%d %H:%M}"


class Frame(models.Model):
    class Mode(models.TextChoices):
        SINGLE = "single", "Single"
        DOUBLE = "double", "Double"
        CENTURY = "century", "Century"
        HOURLY = "hourly", "Per hour"

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        QUIT = "quit", "Quit"

    class Side(models.TextChoices):
        A = "A", "Team A / Player 1"
        B = "B", "Team B / Player 2"

    table_day = models.ForeignKey(
        TableDay, on_delete=models.PROTECT, related_name="frames"
    )
    mode = models.CharField(max_length=10, choices=Mode.choices)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.RUNNING
    )
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    minutes = models.PositiveIntegerField(null=True, blank=True)
    price_charged = models.PositiveIntegerField(null=True, blank=True)
    rate_charged = models.PositiveIntegerField(null=True, blank=True)
    losing_side = models.CharField(
        max_length=1, choices=Side.choices, blank=True
    )
    quit_reason = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    quit_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="quit_frames",
    )

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.table_day.table} {self.get_mode_display()} {self.started_at:%H:%M}"


class FramePlayer(models.Model):
    frame = models.ForeignKey(
        Frame, on_delete=models.PROTECT, related_name="players"
    )
    side = models.CharField(max_length=1, choices=Frame.Side.choices)
    customer = models.ForeignKey(
        Customer, null=True, blank=True,
        on_delete=models.PROTECT, related_name="frame_entries",
    )
    name = models.CharField(max_length=100)
    amount_charged = models.PositiveIntegerField(default=0)
    is_payer = models.BooleanField(default=False)

    class Meta:
        ordering = ["side", "id"]

    def __str__(self):
        return f"{self.name} ({self.frame})"

