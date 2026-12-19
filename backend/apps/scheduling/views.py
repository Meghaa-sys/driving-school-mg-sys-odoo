from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response

from apps.accounts.models import User
from apps.enquiries.views import EnquiryPagination
from apps.training.models import Enrollment
from apps.training.views import StaffViewSet
from common.permissions.roles import HasAllowedRole

from . import attendance, services
from .models import Assessment, Attendance, Booking, Instructor, InstructorWindow, Vehicle
from .serializers import (
    AssessmentInputSerializer, AssessmentSerializer, AttendanceCodeSerializer, AttendanceSerializer,
    AvailabilitySerializer, BookingEventSerializer, BookingSerializer, EntitlementBalanceSerializer,
    EntitlementEntrySerializer, EntitlementGrantSerializer, InstructorSerializer, ReservationSerializer,
    IssuedAttendanceCodeSerializer, SlotSerializer, VehicleSerializer, WindowSerializer,
)

STAFF_ROLES = (User.Role.ADMIN, User.Role.OFFICE)
LESSON_STAFF_ROLES = (*STAFF_ROLES, User.Role.INSTRUCTOR)


class InstructorViewSet(StaffViewSet):
    queryset = Instructor.objects.prefetch_related("courses")
    serializer_class = InstructorSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        user = User.objects.select_for_update().get(pk=serializer.validated_data["user"].pk)
        if user.role != User.Role.INSTRUCTOR or not user.is_active:
            raise serializers.ValidationError({"user": "An active instructor account is required."})
        if Instructor.objects.filter(user=user).exists():
            raise serializers.ValidationError({"user": "This user already has an instructor profile."})
        serializer.save(user=user)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        self.queryset = Instructor.objects.select_for_update()
        return super().update(request, *args, **kwargs)


class VehicleViewSet(StaffViewSet):
    queryset = Vehicle.objects.all()
    serializer_class = VehicleSerializer

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        self.queryset = Vehicle.objects.select_for_update()
        return super().update(request, *args, **kwargs)


class InstructorWindowViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin, viewsets.GenericViewSet,
):
    permission_classes = [HasAllowedRole]
    allowed_roles = STAFF_ROLES
    pagination_class = EnquiryPagination
    queryset = InstructorWindow.objects.all()
    serializer_class = WindowSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        instructor = Instructor.objects.select_for_update().get(pk=serializer.validated_data["instructor"].pk)
        if serializer.validated_data["kind"] == InstructorWindow.Kind.LEAVE:
            overlaps = services.overlapping_bookings(
                serializer.validated_data["starts_at"], serializer.validated_data["ends_at"],
            )
            if overlaps.filter(instructor=instructor).exists():
                raise services.SchedulingConflict("Reschedule overlapping bookings before adding leave.")
        serializer.save(instructor=instructor)

    @transaction.atomic
    def perform_destroy(self, instance):
        Instructor.objects.select_for_update().get(pk=instance.instructor_id)
        if instance.kind == InstructorWindow.Kind.SHIFT:
            bookings = instance.instructor.bookings.filter(
                cancelled_at__isnull=True, starts_at__gte=instance.starts_at,
            )
            if bookings.filter(starts_at__gt=timezone.now(), ends_at__lte=instance.ends_at).exists():
                raise services.SchedulingConflict("Reschedule bookings in this shift before removing it.")
        instance.delete()


class BookingViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasAllowedRole]
    allowed_roles = (*STAFF_ROLES, User.Role.LEARNER, User.Role.INSTRUCTOR, User.Role.PARENT)
    pagination_class = EnquiryPagination
    queryset = Booking.objects.all()
    serializer_class = BookingSerializer

    def get_queryset(self):
        return services.bookings_visible_to(self.request.user, super().get_queryset())

    def get_permissions(self):
        if self.action == "create":
            self.allowed_roles = STAFF_ROLES
        if self.action == "record_assessment":
            self.allowed_roles = LESSON_STAFF_ROLES
        return super().get_permissions()

    @extend_schema(request=ReservationSerializer, responses={201: BookingSerializer})
    def create(self, request):
        serializer = ReservationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = services.reserve(**serializer.validated_data, actor=request.user)
        return Response(self.get_serializer(booking).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=ReservationSerializer, responses=AvailabilitySerializer)
    @action(detail=False, methods=["post"], allowed_roles=STAFF_ROLES, url_path="availability")
    def availability(self, request):
        serializer = ReservationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = services.availability_conflict(**serializer.validated_data)
        return Response(AvailabilitySerializer({"available": reason is None, "reason": reason}).data)

    @extend_schema(request=SlotSerializer, responses=BookingSerializer)
    @action(detail=True, methods=["post"], allowed_roles=STAFF_ROLES)
    def reschedule(self, request, pk=None):
        booking = self.get_object()
        serializer = SlotSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = services.reserve(
            **serializer.validated_data, enrollment=None, actor=request.user, booking_id=booking.pk,
        )
        return Response(self.get_serializer(updated).data)

    @extend_schema(request=None, responses=BookingSerializer)
    @action(detail=True, methods=["post"], allowed_roles=STAFF_ROLES)
    def cancel(self, request, pk=None):
        booking = services.cancel(self.get_object().pk, request.user)
        return Response(self.get_serializer(booking).data)

    @extend_schema(responses=BookingEventSerializer(many=True))
    @action(detail=True, url_path="history", allowed_roles=STAFF_ROLES)
    def history(self, request, pk=None):
        page = self.paginate_queryset(self.get_object().events.all())
        return self.get_paginated_response(BookingEventSerializer(page, many=True).data)

    @extend_schema(request=None, responses=IssuedAttendanceCodeSerializer)
    @action(detail=True, methods=["post"], url_path="attendance-token", allowed_roles=LESSON_STAFF_ROLES)
    def attendance_token(self, request, pk=None):
        token = attendance.issue_token(self.get_object())
        return Response(IssuedAttendanceCodeSerializer({
            "token": token, "expires_in_seconds": attendance.TOKEN_LIFETIME_SECONDS,
        }).data, headers={"Cache-Control": "no-store"})

    @extend_schema(request=AttendanceCodeSerializer, responses={200: AttendanceSerializer, 201: AttendanceSerializer})
    @action(detail=True, methods=["post"], url_path="check-in", allowed_roles=(User.Role.LEARNER,))
    def check_in(self, request, pk=None):
        booking = self.get_object()
        serializer = AttendanceCodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record, created = attendance.check_in(booking.pk, serializer.validated_data["token"])
        return Response(AttendanceSerializer(record).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @extend_schema(responses=AttendanceSerializer)
    @action(detail=True, url_path="attendance")
    def attendance_detail(self, request, pk=None):
        record = get_object_or_404(Attendance, booking=self.get_object())
        return Response(AttendanceSerializer(record).data)

    @extend_schema(responses=AssessmentSerializer)
    @action(detail=True)
    def assessment(self, request, pk=None):
        assessment = get_object_or_404(Assessment, booking=self.get_object())
        return Response(AssessmentSerializer(assessment).data)

    @extend_schema(request=AssessmentInputSerializer, responses={201: AssessmentSerializer})
    @assessment.mapping.post
    def record_assessment(self, request, pk=None):
        booking = self.get_object()
        serializer = AssessmentInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assessment = attendance.assess(booking.pk, request.user, **serializer.validated_data)
        return Response(AssessmentSerializer(assessment).data, status=status.HTTP_201_CREATED)


class LessonCreditViewSet(viewsets.GenericViewSet):
    permission_classes = [HasAllowedRole]
    allowed_roles = STAFF_ROLES
    pagination_class = EnquiryPagination
    queryset = Enrollment.objects.all()
    serializer_class = EntitlementEntrySerializer

    @extend_schema(responses=EntitlementEntrySerializer(many=True))
    def list(self, request, enrollment_id):
        enrollment = get_object_or_404(self.get_queryset(), pk=enrollment_id)
        page = self.paginate_queryset(enrollment.lesson_entries.all())
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @extend_schema(request=EntitlementGrantSerializer, responses={200: EntitlementEntrySerializer, 201: EntitlementEntrySerializer})
    def create(self, request, enrollment_id):
        enrollment = get_object_or_404(self.get_queryset(), pk=enrollment_id)
        serializer = EntitlementGrantSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry, created = services.grant_lessons(enrollment, request.user, **serializer.validated_data)
        return Response(self.get_serializer(entry).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @extend_schema(responses=EntitlementBalanceSerializer)
    def balance(self, request, enrollment_id):
        enrollment = get_object_or_404(self.get_queryset(), pk=enrollment_id)
        return Response(EntitlementBalanceSerializer({"remaining_lessons": services.remaining_lessons(enrollment)}).data)
