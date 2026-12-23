"""Pytest fixtures shared across hotel-finance test suites."""
import pytest
from rest_framework.test import APIClient
from apps.accounts.models import User, UserRole


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(
        username="hotel_admin",
        email="admin@hotel.test",
        password="AdminStrongPass!123",
        first_name="Hotel",
        last_name="Admin",
        role=UserRole.ADMIN,
    )


@pytest.fixture
def staff_user(db):
    return User.objects.create_user(
        username="front_staff",
        email="staff@hotel.test",
        password="StaffStrongPass!123",
        first_name="Front",
        last_name="Staff",
        role=UserRole.STAFF,
    )


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def admin_client(admin_user):
    client = APIClient()
    client.force_authenticate(user=admin_user)
    return client


@pytest.fixture
def staff_client(staff_user):
    client = APIClient()
    client.force_authenticate(user=staff_user)
    return client
