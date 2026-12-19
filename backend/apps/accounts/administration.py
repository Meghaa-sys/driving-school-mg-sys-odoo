from django.db import IntegrityError, transaction
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.enquiries.views import EnquiryPagination
from common.permissions.roles import HasAllowedRole

from .models import AccountAuditEvent, User
from .serializers import AccountCreateSerializer, AccountPasswordSerializer, AccountSerializer


class AccountViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasAllowedRole]
    allowed_roles = (User.Role.ADMIN,)
    pagination_class = EnquiryPagination
    queryset = User.objects.order_by("username")
    serializer_class = AccountSerializer

    @extend_schema(request=AccountCreateSerializer, responses={201: AccountSerializer})
    def create(self, request):
        serializer = AccountCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                account = serializer.save()
                self.audit(account, "account_created")
        except IntegrityError as exc:
            data = serializer.validated_data
            if User.objects.filter(username=data["username"]).exists() or User.objects.filter(email__iexact=data["email"]).exists():
                raise serializers.ValidationError("An account already uses these credentials.") from exc
            if data.get("phone") and User.objects.filter(phone=data["phone"]).exists():
                raise serializers.ValidationError({"phone": "An account already uses this phone number."}) from exc
            raise
        return Response(self.get_serializer(account).data, status=status.HTTP_201_CREATED)

    def audit(self, account, change):
        AccountAuditEvent.objects.create(user=account, actor=self.request.user, action=change)

    def account_for_update(self):
        self.queryset = self.get_queryset().select_for_update()
        account = self.get_object()
        if account.role == User.Role.ADMIN or account.is_superuser or account.is_staff:
            raise serializers.ValidationError("Privileged accounts are managed outside this API.")
        return account

    @extend_schema(request=None, responses=AccountSerializer)
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def deactivate(self, request, pk=None):
        account = self.account_for_update()
        if account.is_active:
            account.is_active = False
            account.set_unusable_password()
            account.save(update_fields=["is_active", "password"])
            self.audit(account, "account_deactivated")
        return Response(self.get_serializer(account).data)

    @extend_schema(request=AccountPasswordSerializer, responses=AccountSerializer)
    @action(detail=True, methods=["post"], url_path="reset-password")
    @transaction.atomic
    def reset_password(self, request, pk=None):
        account = self.account_for_update()
        serializer = AccountPasswordSerializer(data=request.data, context={"user": account})
        serializer.is_valid(raise_exception=True)
        account.set_password(serializer.validated_data["password"])
        account.save(update_fields=["password"])
        self.audit(account, "admin_password_reset")
        return Response(self.get_serializer(account).data)

    @extend_schema(request=None, responses=AccountSerializer)
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def activate(self, request, pk=None):
        account = self.account_for_update()
        if not account.is_active:
            if not account.has_usable_password():
                raise serializers.ValidationError("Set a password before activating this account.")
            account.is_active = True
            account.save(update_fields=["is_active"])
            self.audit(account, "account_activated")
        return Response(self.get_serializer(account).data)
