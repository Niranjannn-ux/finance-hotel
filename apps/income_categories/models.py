"""Reusable income source categories for Online Payments income."""
from django.db import models
from django.db.models.functions import Lower
from apps.core.models import AuditTrackedModel


class IncomeCategory(AuditTrackedModel):
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="uniq_income_category_name_ci",
            )
        ]
        verbose_name = "Income Source Category"
        verbose_name_plural = "Income Source Categories"

    def save(self, *args, **kwargs):
        self.name = " ".join(self.name.strip().split())
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name
