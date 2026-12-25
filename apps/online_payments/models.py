"""Models for Online Payments (expenses, income, and explicit daily opening balances) per Business."""
from decimal import Decimal
from django.db import models
from django.db.models import Q
from apps.core.models import AuditTrackedModel, CancellableFinancialModel
from apps.core.validators import validate_non_negative_amount, validate_positive_amount
from apps.expense_categories.models import ExpenseCategory
from apps.income_categories.models import IncomeCategory


class OnlineExpense(CancellableFinancialModel):
    business = models.ForeignKey(
        "accounts.Business",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="online_expenses",
        db_index=True,
    )
    date = models.DateField(db_index=True)
    category = models.ForeignKey(
        ExpenseCategory,
        on_delete=models.PROTECT,
        related_name="online_expenses",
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
                name="chk_online_expense_amount_positive",
            )
        ]
        verbose_name = "Online Expense"
        verbose_name_plural = "Online Expenses"

    def __str__(self) -> str:
        status_label = " [CANCELLED]" if self.is_cancelled else ""
        return f"{self.date} - {self.category.name}: ₹{self.amount}{status_label}"


class OnlineIncome(CancellableFinancialModel):
    business = models.ForeignKey(
        "accounts.Business",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="online_incomes",
        db_index=True,
    )
    date = models.DateField(db_index=True)
    income_source = models.ForeignKey(
        IncomeCategory,
        on_delete=models.PROTECT,
        related_name="online_incomes",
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
            models.Index(fields=["income_source", "date"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal("0.00")),
                name="chk_online_income_amount_positive",
            )
        ]
        verbose_name = "Online Income"
        verbose_name_plural = "Online Incomes"

    def __str__(self) -> str:
        status_label = " [CANCELLED]" if self.is_cancelled else ""
        return f"{self.date} - {self.income_source.name}: ₹{self.amount}{status_label}"


class DailyOnlineBalance(AuditTrackedModel):
    """
    Stores the explicit opening Online Payments account balance for a business day.
    Unique per (business, date).
    """

    business = models.ForeignKey(
        "accounts.Business",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="daily_online_balances",
        db_index=True,
    )
    date = models.DateField(db_index=True)
    opening_balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[validate_non_negative_amount],
        help_text="Explicit Online Payments opening account balance for this business day.",
    )
    note = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-date"]
        constraints = [
            models.UniqueConstraint(
                fields=["business", "date"],
                name="uniq_daily_online_balance_business_date",
            ),
            models.CheckConstraint(
                condition=Q(opening_balance__gte=Decimal("0.00")),
                name="chk_daily_online_opening_balance_non_negative",
            ),
        ]
        verbose_name = "Daily Online Opening Balance"
        verbose_name_plural = "Daily Online Opening Balances"

    def __str__(self) -> str:
        return f"{self.date} - Online Opening Balance: ₹{self.opening_balance}"
