"""Smoke tests verifying all modular Bootstrap 5 frontend routes and API docs render cleanly."""
import pytest
from django.test import Client


@pytest.mark.django_db
@pytest.mark.parametrize(
    "url",
    [
        "/",
        "/dashboard/",
        "/login/",
        "/signup/",
        "/cash/",
        "/online/expenses/",
        "/online/income/",
        "/reports/daily/",
        "/reports/history/",
        "/categories/expenses/",
        "/categories/income/",
        "/users/",
        "/printing/",
        "/api/health/",
        "/api/docs/",
        "/api/redoc/",
    ],
)
def test_frontend_and_docs_pages_return_200(url):
    client = Client()
    resp = client.get(url)
    assert resp.status_code == 200
