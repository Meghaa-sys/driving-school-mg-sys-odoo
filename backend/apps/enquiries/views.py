from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.generics import get_object_or_404
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from apps.accounts.models import User
from common.permissions.roles import HasAllowedRole
from .models import Enquiry, EnquiryConversion, EnquiryStatusChange
from .serializers import EnquiryConversionSerializer, EnquirySerializer, EnquiryStatusChangeSerializer


class EnquiryPagination(PageNumberPagination):
    page_size = 50


class EnquiryViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                     mixins.UpdateModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasAllowedRole]
    allowed_roles = (User.Role.ADMIN, User.Role.OFFICE)
    serializer_class = EnquirySerializer
    pagination_class = EnquiryPagination
    queryset = Enquiry.objects.all()

    @transaction.atomic
    def perform_create(self, serializer):
        enquiry = serializer.save()
        EnquiryStatusChange.objects.create(enquiry=enquiry, new_status=enquiry.status, changed_by=self.request.user)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        self.queryset = self.get_queryset().select_for_update()
        return super().update(request, *args, **kwargs)

    def perform_update(self, serializer):
        previous_status = serializer.instance.status
        enquiry = serializer.save()
        if enquiry.status != previous_status:
            EnquiryStatusChange.objects.create(enquiry=enquiry, previous_status=previous_status,
                                               new_status=enquiry.status, changed_by=self.request.user)

    @action(detail=True, methods=["get"], serializer_class=EnquiryStatusChangeSerializer)
    def history(self, request, pk=None):
        enquiry = self.get_object()
        page = self.paginate_queryset(enquiry.status_changes.all())
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @action(detail=True, url_path="conversion", serializer_class=EnquiryConversionSerializer)
    def conversion(self, request, pk=None):
        record = get_object_or_404(EnquiryConversion, enquiry=self.get_object())
        return Response(self.get_serializer(record).data)

    @extend_schema(responses={200: EnquiryConversionSerializer, 201: EnquiryConversionSerializer})
    @conversion.mapping.post
    @transaction.atomic
    def convert(self, request, pk=None):
        self.queryset = self.get_queryset().select_for_update()
        enquiry = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        learner = serializer.validated_data["learner"]

        existing = EnquiryConversion.objects.filter(enquiry=enquiry).first()
        if existing:
            if existing.learner_id != learner.pk:
                raise serializers.ValidationError({"learner": "This enquiry has already been linked to a learner."})
            return Response(self.get_serializer(existing).data)
        if enquiry.status == Enquiry.Status.CLOSED:
            raise serializers.ValidationError({"status": "Reopen this enquiry before converting it."})
        if learner.user.role != User.Role.LEARNER or not learner.user.is_active:
            raise serializers.ValidationError({"learner": "An active learner account is required."})

        record = serializer.save(enquiry=enquiry, converted_by=request.user)
        previous_status = enquiry.status
        enquiry.status = Enquiry.Status.CONVERTED
        enquiry.save(update_fields=["status", "updated_at"])
        EnquiryStatusChange.objects.create(
            enquiry=enquiry, previous_status=previous_status, new_status=enquiry.status, changed_by=request.user,
        )
        return Response(self.get_serializer(record).data, status=status.HTTP_201_CREATED)
