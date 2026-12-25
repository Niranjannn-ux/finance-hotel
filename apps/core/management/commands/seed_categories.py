"""
Optional management command to seed standard reusable expense and income category names
without creating any synthetic financial transactions.
"""
from django.core.management.base import BaseCommand, CommandError
from apps.accounts.models import Business
from apps.expense_categories.models import ExpenseCategoryType
from apps.expense_categories.services import get_or_create_expense_category
from apps.income_categories.services import get_or_create_income_category

DEFAULT_EXPENSE_CATEGORIES = [
    ("Chicken", ExpenseCategoryType.CASH),
    ("Vegetables", ExpenseCategoryType.CASH),
    ("Groceries", ExpenseCategoryType.BOTH),
    ("Staff Salary", ExpenseCategoryType.BOTH),
    ("Gas", ExpenseCategoryType.CASH),
    ("Rice", ExpenseCategoryType.CASH),
    ("Online Supplier Payment", ExpenseCategoryType.ONLINE),
    ("Online Salary Payment", ExpenseCategoryType.ONLINE),
    ("Electricity Bill", ExpenseCategoryType.ONLINE),
    ("Other Expenses", ExpenseCategoryType.BOTH),
]

DEFAULT_INCOME_SOURCES = [
    "Customer UPI Payments",
    "Online Customer Payments",
    "Other Online Income",
]


class Command(BaseCommand):
    help = "Seed standard reusable expense categories and online income sources (no financial transactions)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--business-slug",
            type=str,
            default="",
            help="Slug of the target business workspace (defaults to the first active business).",
        )

    def handle(self, *args, **options):
        slug = (options.get("business_slug") or "").strip()
        if slug:
            business = Business.objects.filter(slug=slug).first()
            if not business:
                raise CommandError(f"No business found with slug '{slug}'.")
        else:
            business = Business.objects.filter(is_active=True).order_by("id").first()
            if not business:
                raise CommandError("No active business exists. Create a business first.")

        created_exp = 0
        for name, cat_type in DEFAULT_EXPENSE_CATEGORIES:
            _, created = get_or_create_expense_category(
                name=name,
                category_type=cat_type,
                business=business,
            )
            if created:
                created_exp += 1

        created_inc = 0
        for name in DEFAULT_INCOME_SOURCES:
            _, created = get_or_create_income_category(name=name, business=business)
            if created:
                created_inc += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Done for '{business.name}'. Created {created_exp} expense categories and {created_inc} income sources."
            )
        )
