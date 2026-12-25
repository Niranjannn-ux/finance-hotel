"""Multi-tenant Business model and Custom User model with Admin and Staff roles."""
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.templatetags.static import static
from django.utils.text import slugify


class Business(models.Model):
    """Represents an isolated hotel / restaurant / shop tenant."""

    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=160, unique=True, db_index=True)
    address = models.CharField(max_length=255, blank=True, default="")
    phone = models.CharField(max_length=50, blank=True, default="")
    logo = models.ImageField(upload_to="business_logos/", null=True, blank=True)
    static_logo_path = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Optional static asset path for built-in business logo (e.g. img/janatha-hotel-icon.png).",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Business"
        verbose_name_plural = "Businesses"

    def save(self, *args, **kwargs):
        self.name = " ".join(self.name.strip().split())
        if not self.slug:
            base = slugify(self.name) or "business"
            candidate = base
            counter = 1
            while Business.objects.exclude(pk=self.pk).filter(slug=candidate).exists():
                counter += 1
                candidate = f"{base}-{counter}"
            self.slug = candidate
        super().save(*args, **kwargs)

    @property
    def logo_url(self) -> str:
        if self.logo:
            try:
                return self.logo.url
            except ValueError:
                pass
        if self.static_logo_path:
            return static(self.static_logo_path)
        return static("img/platform-logo.svg")

    def __str__(self) -> str:
        return self.name


class UserRole(models.TextChoices):
    ADMIN = "ADMIN", "Admin"
    STAFF = "STAFF", "Staff"


class User(AbstractUser):
    business = models.ForeignKey(
        Business,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="users",
        db_index=True,
    )
    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.STAFF,
        db_index=True,
    )
    phone = models.CharField(max_length=20, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["username"]
        verbose_name = "User"
        verbose_name_plural = "Users"

    @property
    def is_admin_role(self) -> bool:
        return self.is_superuser or self.role == UserRole.ADMIN

    @property
    def is_staff_role(self) -> bool:
        return self.role == UserRole.STAFF

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = UserRole.ADMIN
            self.is_staff = True
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        biz = f" @ {self.business.name}" if self.business_id else ""
        return f"{self.username} ({self.get_role_display()}{biz})"
