"""Models for daily cash expenses and manually entered physical cash balances (per Business)."""
from decimal import Decimal
from django.db import models
from django.db.models import Q
from apps.core.models import AuditTrackedModel, CancellableFinancialModel
from apps.core.validators import validate_non_negative_amount, validate_positive_amount
from apps.expense_categories.models import ExpenseCategory


class CashExpense(CancellableFinancialModel):
    business = models.ForeignKey(
        "accounts.Business",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cash_expenses",
        db_index=True,
    )
    date = models.DateField(db_index=True)
    category = models.ForeignKey(
        ExpenseCategory,
        on_delete=models.PROTECT,
        related_name="cash_expenses",
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[validate_positive_amount],
    )
    note = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-date", "-created_at", "-id"]
        indexes = [
            models.Index(fields=["business", "date", "is_cancelled"]),
            models.Index(fields=["category", "date"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal("0.00")),
                name="chk_cash_expense_amount_positive",
            )
        ]
        verbose_name = "Cash Expense"
        verbose_name_plural = "Cash Expenses"

    def __str__(self) -> str:
        status_label = " [CANCELLED]" if self.is_cancelled else ""
        return f"{self.date} - {self.category.name}: ₹{self.amount}{status_label}"


class DailyCashBalance(AuditTrackedModel):
    """
    Stores the manually entered physical cash balance remaining at the end of a business day.
    Unique per (business, date).
    """

    business = models.ForeignKey(
        "accounts.Business",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="daily_cash_balances",
        db_index=True,
    )
    date = models.DateField(db_index=True)
    physical_cash_balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[validate_non_negative_amount],
        help_text="Actual physical cash balance remaining after cash expenses.",
    )
    note = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-date"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "date"],
                name="uniq_daily_cash_balance_business_date",
            ),
            models.CheckConstraint(
                condition=Q(physical_cash_balance__gte=Decimal("0.00")),
                name="chk_daily_cash_balance_non_negative",
            ),
        ]
        verbose_name = "Daily Physical Cash Balance"
        verbose_name_plural = "Daily Physical Cash Balances"

    def __str__(self) -> str:
        return f"{self.date} - Physical Cash Balance: ₹{self.physical_cash_balance}"
