"""Daily financial report snapshot model (prevents duplicate daily closing records)."""
from decimal import Decimal
from django.conf import settings
from django.db import models
from apps.core.models import AuditTrackedModel


class DailyReportSnapshot(AuditTrackedModel):
    """
    Optional persisted daily closing snapshot generated from Cash Management
    and Online Payments calculation services. Unique per (business, date).
    """

    business = models.ForeignKey(
        "accounts.Business",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="daily_report_snapshots",
        db_index=True,
    )
    date = models.DateField(db_index=True)

    # Cash section
    total_cash_expense = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    physical_cash_balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_cash = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    # Online Payments section
    total_online_expense = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_online_income = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_online_payment_income = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="Gross online transaction volume (Online Expense + Online Income).",
    )
    online_net_movement = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    online_opening_balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    online_closing_balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    # Final financial summary
    total_business = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_expense = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    is_finalized = models.BooleanField(default=False, db_index=True)
    finalized_at = models.DateTimeField(null=True, blank=True)
    finalized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="finalized_daily_reports",
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-date"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "date"],
                name="uniq_daily_report_snapshot_business_date",
            )
        ]
        verbose_name = "Daily Report Snapshot"
        verbose_name_plural = "Daily Report Snapshots"

    def __str__(self) -> str:
        state = "Finalized" if self.is_finalized else "Draft"
        return f"Daily Report {self.date} ({state}) - Business: ₹{self.total_business}"
