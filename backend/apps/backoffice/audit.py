from rest_framework import generics, serializers

from apps.accounts.models import AccountAuditEvent, User
from apps.enquiries.views import EnquiryPagination
from common.permissions.roles import HasAllowedRole

from .models import FinanceEvent


class AccountEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountAuditEvent
        fields = ("id", "user", "actor", "action", "created_at")
        read_only_fields = fields


class FinanceEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinanceEvent
        fields = ("id", "kind", "record_id", "created_by", "created_at")
        read_only_fields = fields


class AdminAuditList(generics.ListAPIView):
    permission_classes = [HasAllowedRole]
    allowed_roles = (User.Role.ADMIN,)
    pagination_class = EnquiryPagination


class AccountAuditView(AdminAuditList):
    queryset = AccountAuditEvent.objects.order_by("-created_at", "-id")
    serializer_class = AccountEventSerializer


class FinanceAuditView(AdminAuditList):
    queryset = FinanceEvent.objects.all()
    serializer_class = FinanceEventSerializer
