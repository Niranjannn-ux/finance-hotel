"""Shared abstract base models for audit tracking and soft-cancellation."""
from django.conf import settings
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class AuditTrackedModel(TimeStampedModel):
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_updated",
    )

    class Meta:
        abstract = True


class ActiveFinancialManager(models.Manager):
    """Returns only non-cancelled financial records."""

    def get_queryset(self):
        return super().get_queryset().filter(is_cancelled=False)


class CancellableFinancialModel(AuditTrackedModel):
    """
    Base model for monetary transactions.
    Supports controlled cancellation (soft-delete) and idempotency keys
    instead of permanent deletion.
    """

    is_cancelled = models.BooleanField(default=False, db_index=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_cancelled",
    )
    cancellation_reason = models.CharField(max_length=255, blank=True, default="")
    client_request_id = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        help_text="Optional idempotency key to prevent accidental duplicate submissions.",
    )

    objects = models.Manager()
    active_objects = ActiveFinancialManager()

    class Meta:
        abstract = True

    def cancel(self, user=None, reason: str = "") -> None:
        self.is_cancelled = True
        self.cancelled_at = timezone.now()
        self.cancelled_by = user
        self.cancellation_reason = reason[:255] if reason else ""
        if user is not None:
            self.updated_by = user
        self.save(
            update_fields=[
                "is_cancelled",
                "cancelled_at",
                "cancelled_by",
                "cancellation_reason",
                "updated_by",
                "updated_at",
            ]
        )
