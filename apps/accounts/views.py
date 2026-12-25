"""Views for multi-tenant JWT authentication, business profile, and role-based user management."""
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from apps.audit_logs.models import AuditAction
from apps.audit_logs.services import record_audit_log
from apps.core.pagination import StandardResultsSetPagination
from apps.core.utils import get_client_ip
from .models import User
from .permissions import IsAdminOrReadOnly, IsAdminRole
from .serializers import (
    BusinessSerializer,
    ChangePasswordSerializer,
    CustomTokenObtainPairSerializer,
    LogoutSerializer,
    RegisterSerializer,
    UserCreateSerializer,
    UserSerializer,
    UserUpdateSerializer,
)
from .services import (
    create_user,
    deactivate_user,
    logout_user,
    register_business_and_admin,
    update_user,
)


class LoginView(TokenObtainPairView):
    permission_classes = [AllowAny]
    serializer_class = CustomTokenObtainPairSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record_audit_log(
            model_name="User",
            object_id=serializer.user.pk,
            action=AuditAction.LOGIN,
            user=serializer.user,
            business=serializer.user.business,
            ip_address=get_client_ip(request),
        )
        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class RefreshTokenView(TokenRefreshView):
    permission_classes = [AllowAny]


class RegisterView(APIView):
    """Public self-registration: creates an isolated Business tenant and its Admin account."""

    permission_classes = [AllowAny]
    serializer_class = RegisterSerializer

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        business_name = data.pop("business_name")
        business_address = data.pop("business_address", "")
        business_phone = data.pop("business_phone", "")
        data.pop("confirm_password", None)

        business, user = register_business_and_admin(
            business_name=business_name,
            business_address=business_address,
            business_phone=business_phone,
            user_data=data,
            ip_address=get_client_ip(request),
        )
        refresh = RefreshToken.for_user(user)
        refresh["username"] = user.username
        refresh["role"] = user.role
        refresh["business_id"] = business.id
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = LogoutSerializer

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            logout_user(
                refresh_token=serializer.validated_data["refresh"],
                user=request.user,
                ip_address=get_client_ip(request),
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"detail": "Successfully logged out."}, status=status.HTTP_200_OK)


class MeView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserSerializer

    def get(self, request):
        return Response(UserSerializer(request.user).data, status=status.HTTP_200_OK)


class BusinessProfileView(APIView):
    """Read (Staff/Admin) or update (Admin only) the signed-in user's own Business profile & logo."""

    permission_classes = [IsAdminOrReadOnly]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    serializer_class = BusinessSerializer

    def get(self, request):
        if not request.user.business:
            return Response({"detail": "No business assigned to this account."}, status=status.HTTP_404_NOT_FOUND)
        return Response(BusinessSerializer(request.user.business).data, status=status.HTTP_200_OK)

    def patch(self, request):
        return self._update(request, partial=True)

    def put(self, request):
        return self._update(request, partial=False)

    def _update(self, request, *, partial: bool):
        business = request.user.business
        if not business:
            return Response({"detail": "No business assigned to this account."}, status=status.HTTP_404_NOT_FOUND)
        previous = {"name": business.name, "address": business.address, "phone": business.phone}
        serializer = BusinessSerializer(business, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()

        # Keep active printer config header synced if name/address/phone changed
        from apps.thermal_printing.models import PrinterConfiguration

        PrinterConfiguration.objects.filter(business=updated).update(
            hotel_name=updated.name,
            hotel_address=updated.address,
            hotel_phone=updated.phone,
        )

        record_audit_log(
            model_name="Business",
            object_id=updated.pk,
            action=AuditAction.UPDATE,
            user=request.user,
            business=updated,
            previous_data=previous,
            new_data={"name": updated.name, "address": updated.address, "phone": updated.phone},
            ip_address=get_client_ip(request),
        )
        return Response(BusinessSerializer(updated).data, status=status.HTTP_200_OK)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ChangePasswordSerializer

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(serializer.validated_data["old_password"]):
            return Response(
                {"old_password": ["Current password is incorrect."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password", "updated_at"])
        record_audit_log(
            model_name="User",
            object_id=user.pk,
            action=AuditAction.UPDATE,
            user=user,
            business=user.business,
            reason="Password changed",
            ip_address=get_client_ip(request),
        )
        return Response({"detail": "Password updated successfully."}, status=status.HTTP_200_OK)


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.select_related("business").all().order_by("username")
    permission_classes = [IsAdminRole]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["role", "is_active"]
    search_fields = ["username", "first_name", "last_name", "email", "phone"]
    ordering_fields = ["username", "role", "created_at"]

    def get_queryset(self):
        return super().get_queryset().filter(business=self.request.user.business)

    def get_serializer_class(self):
        if self.action == "create":
            return UserCreateSerializer
        if self.action in ("update", "partial_update"):
            return UserUpdateSerializer
        return UserSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data["business"] = request.user.business
        user = create_user(
            validated_data=data,
            actor=request.user,
            ip_address=get_client_ip(request),
        )
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        if not data.get("password"):
            data.pop("password", None)
        user = update_user(
            user=instance,
            validated_data=data,
            actor=request.user,
            ip_address=get_client_ip(request),
        )
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.pk == request.user.pk:
            return Response(
                {"detail": "You cannot deactivate your own account."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        deactivate_user(
            user=instance,
            actor=request.user,
            ip_address=get_client_ip(request),
        )
        return Response(
            {"detail": f"User '{instance.username}' has been deactivated."},
            status=status.HTTP_200_OK,
        )
