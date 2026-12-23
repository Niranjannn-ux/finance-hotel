"""URL routing for Expense Categories API."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import ExpenseCategoryViewSet

router = DefaultRouter()
router.register(r"", ExpenseCategoryViewSet, basename="expense-category")

urlpatterns = [
    path("", include(router.urls)),
]
