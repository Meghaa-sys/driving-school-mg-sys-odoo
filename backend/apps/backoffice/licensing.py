from calendar import monthrange
from datetime import date

from django.db import IntegrityError, transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models import User
from apps.enquiries.views import EnquiryPagination
from apps.scheduling.services import SchedulingConflict
from apps.training.models import Learner
from common.permissions.roles import HasAllowedRole

from .models import LicenceApplication, RtoAppointment, RtoSlot

STAFF_ROLES = (User.Role.ADMIN, User.Role.OFFICE)


def add_calendar_months(day, months):
    year, month_index = divmod(day.year * 12 + day.month - 1 + months, 12)
    month = month_index + 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


class LicenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = LicenceApplication
        fields = ("id", "learner", "category", "reference", "eligible_from", "issued_on", "expires_on")
        read_only_fields = ("id", "issued_on", "expires_on")


class IssueLicenceSerializer(serializers.Serializer):
    issued_on = serializers.DateField()
    validity_months = serializers.IntegerField(min_value=1, max_value=1200)


class RtoSlotSerializer(serializers.ModelSerializer):
    capacity = serializers.IntegerField(min_value=1, max_value=32767)

    class Meta:
        model = RtoSlot
        fields = ("id", "centre", "starts_at", "capacity")
        read_only_fields = ("id",)

    def validate_starts_at(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("The slot must start in the future.")
        return value


class AppointmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = RtoAppointment
        fields = ("id", "application", "slot", "cancelled_at")
        read_only_fields = ("id", "cancelled_at")


class StaffRecordsViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet,
):
    permission_classes = [HasAllowedRole]
    allowed_roles = STAFF_ROLES
    pagination_class = EnquiryPagination

    def create(self, request, *args, **kwargs):
        try:
            return super().create(request, *args, **kwargs)
        except IntegrityError as exc:
            cause = exc.__cause__
            if getattr(cause, "sqlstate", None) == "23505" or getattr(cause, "sqlite_errorname", None) == "SQLITE_CONSTRAINT_UNIQUE":
                raise SchedulingConflict("A record with these details already exists.") from exc
            raise

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class LicenceViewSet(StaffRecordsViewSet):
    queryset = LicenceApplication.objects.all()
    serializer_class = LicenceSerializer

    @extend_schema(request=IssueLicenceSerializer, responses=LicenceSerializer)
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def issue(self, request, pk=None):
        serializer = IssueLicenceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.queryset = self.get_queryset().select_for_update()
        application = self.get_object()
        issued_on = serializer.validated_data["issued_on"]
        if not application.eligible_from <= issued_on <= timezone.localdate():
            raise serializers.ValidationError({"issued_on": "Use a date from eligibility through today."})
        expires_on = add_calendar_months(issued_on, serializer.validated_data["validity_months"])
        if application.issued_on is not None:
            if (application.issued_on, application.expires_on) != (issued_on, expires_on):
                raise SchedulingConflict("This application already has recorded issue dates.")
            return Response(self.get_serializer(application).data)
        if application.appointments.filter(cancelled_at__isnull=True, slot__starts_at__gt=timezone.now()).exists():
            raise SchedulingConflict("Cancel future test appointments before recording issuance.")
        application.issued_on = issued_on
        application.expires_on = expires_on
        application.issued_by = request.user
        application.save(update_fields=["issued_on", "expires_on", "issued_by"])
        return Response(self.get_serializer(application).data)


class RtoSlotViewSet(StaffRecordsViewSet):
    queryset = RtoSlot.objects.all()
    serializer_class = RtoSlotSerializer


class RtoAppointmentViewSet(StaffRecordsViewSet):
    queryset = RtoAppointment.objects.all()
    serializer_class = AppointmentSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        application = LicenceApplication.objects.select_for_update().get(pk=serializer.validated_data["application"].pk)
        Learner.objects.select_for_update().get(pk=application.learner_id)
        slot = RtoSlot.objects.select_for_update().get(pk=serializer.validated_data["slot"].pk)
        now = timezone.now()
        if application.issued_on or slot.starts_at <= now or timezone.localdate(slot.starts_at) < application.eligible_from:
            raise SchedulingConflict("Use a future test slot on or after eligibility for an unissued licence.")
        active = RtoAppointment.objects.filter(cancelled_at__isnull=True)
        if active.filter(slot=slot).count() >= slot.capacity:
            raise SchedulingConflict("This test slot is full.")
        if active.filter(application=application, slot__starts_at__gt=now).exists():
            raise SchedulingConflict("This application already has an upcoming test appointment.")
        if active.filter(application__learner_id=application.learner_id, slot__starts_at=slot.starts_at).exists():
            raise SchedulingConflict("This learner already has an appointment at that time.")
        serializer.save(application=application, slot=slot, created_by=self.request.user)

    @extend_schema(request=None, responses=AppointmentSerializer)
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def cancel(self, request, pk=None):
        appointment = self.get_object()
        LicenceApplication.objects.select_for_update().get(pk=appointment.application_id)
        slot = RtoSlot.objects.select_for_update().get(pk=appointment.slot_id)
        appointment.refresh_from_db()
        if appointment.cancelled_at is None:
            if slot.starts_at <= timezone.now():
                raise SchedulingConflict("Only upcoming appointments can be cancelled.")
            appointment.cancelled_at = timezone.now()
            appointment.cancelled_by = request.user
            appointment.save(update_fields=["cancelled_at", "cancelled_by"])
        return Response(self.get_serializer(appointment).data, status=status.HTTP_200_OK)
