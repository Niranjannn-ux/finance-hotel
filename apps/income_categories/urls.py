"""URL routing for Income Source Categories API."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import IncomeCategoryViewSet

router = DefaultRouter()
router.register(r"", IncomeCategoryViewSet, basename="income-category")

urlpatterns = [
    path("", include(router.urls)),
]
