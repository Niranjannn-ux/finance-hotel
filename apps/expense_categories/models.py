"""Reusable expense categories scoped per Business tenant."""
from django.db import models
from django.db.models.functions import Lower
from apps.core.models import AuditTrackedModel


class ExpenseCategoryType(models.TextChoices):
    CASH = "CASH", "Cash Expense"
    ONLINE = "ONLINE", "Online Expense"
    BOTH = "BOTH", "Cash & Online"


class ExpenseCategory(AuditTrackedModel):
    business = models.ForeignKey(
        "accounts.Business",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="expense_categories",
        db_index=True,
    )
    name = models.CharField(max_length=120)
    category_type = models.CharField(
        max_length=10,
        choices=ExpenseCategoryType.choices,
        default=ExpenseCategoryType.BOTH,
        db_index=True,
    )
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                "business",
                name="uniq_expense_category_business_name_ci",
            )
        ]
        verbose_name = "Expense Category"
        verbose_name_plural = "Expense Categories"

    def save(self, *args, **kwargs):
        self.name = " ".join(self.name.strip().split())
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.name} ({self.get_category_type_display()})"
