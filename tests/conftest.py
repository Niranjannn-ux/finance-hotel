"""Pytest fixtures shared across hotel-finance test suites."""
import pytest
from rest_framework.test import APIClient
from apps.accounts.models import Business, User, UserRole


@pytest.fixture
def business(db):
    return Business.objects.create(
        name="Janatha Hotel",
        slug="janatha-hotel",
        address="Main Road, City Center",
        phone="+91 98765 43210",
        static_logo_path="img/janatha-hotel-icon.png",
    )


@pytest.fixture
def other_business(db):
    return Business.objects.create(
        name="Spice Garden Restaurant",
        slug="spice-garden",
        address="Beach Road, Kochi",
        phone="+91 99999 11111",
    )


@pytest.fixture
def admin_user(db, business):
    return User.objects.create_user(
        username="hotel_admin",
        email="admin@hotel.test",
        password="AdminStrongPass!123",
        first_name="Hotel",
        last_name="Admin",
        role=UserRole.ADMIN,
        business=business,
    )


@pytest.fixture
def staff_user(db, business):
    return User.objects.create_user(
        username="front_staff",
        email="staff@hotel.test",
        password="StaffStrongPass!123",
        first_name="Front",
        last_name="Staff",
        role=UserRole.STAFF,
        business=business,
    )


@pytest.fixture
def other_admin_user(db, other_business):
    return User.objects.create_user(
        username="spice_admin",
        email="owner@spicegarden.test",
        password="OtherStrongPass!123",
        first_name="Spice",
        last_name="Owner",
        role=UserRole.ADMIN,
        business=other_business,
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


@pytest.fixture
def other_admin_client(other_admin_user):
    client = APIClient()
    client.force_authenticate(user=other_admin_user)
    return client
