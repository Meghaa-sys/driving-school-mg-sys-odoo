from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from apps.accounts.models import User
from apps.backoffice.models import Notification
from apps.training.models import Enrollment, Learner

from .models import Booking, BookingEvent, EntitlementEntry, Instructor, InstructorWindow, Vehicle


class SchedulingConflict(APIException):
    status_code = 409
    default_code = "scheduling_conflict"


def bookings_visible_to(user, queryset=None):
    if queryset is None:
        queryset = Booking.objects.all()
    if not user.is_authenticated or not user.is_active:
        return queryset.none()
    if user.role in (User.Role.ADMIN, User.Role.OFFICE):
        return queryset
    if user.role == User.Role.LEARNER:
        return queryset.filter(learner__user=user)
    if user.role == User.Role.INSTRUCTOR:
        return queryset.filter(instructor__user=user)
    if user.role == User.Role.PARENT:
        return queryset.filter(learner__guardian_links__guardian=user)
    return queryset.none()


def remaining_lessons(enrollment):
    return enrollment.lesson_entries.aggregate(balance=Sum("lessons", default=0))["balance"]


def overlapping_bookings(starts_at, ends_at):
    return Booking.objects.filter(
        cancelled_at__isnull=True, starts_at__lt=ends_at, ends_at__gt=starts_at,
    )


def availability_conflict(enrollment, instructor, vehicle, starts_at, ends_at, booking=None):
    if starts_at <= timezone.now():
        return "The lesson must start in the future."
    if not instructor.courses.filter(pk=enrollment.course_id).exists():
        return "The instructor is not qualified for this course."
    if instructor.user.role != User.Role.INSTRUCTOR or not instructor.user.is_active:
        return "The instructor account is inactive or has a different role."
    if not vehicle.is_active:
        return "The vehicle is inactive."

    windows = instructor.windows
    if not windows.filter(
        kind=InstructorWindow.Kind.SHIFT, starts_at__lte=starts_at, ends_at__gte=ends_at,
    ).exists():
        return "The lesson must fit within an instructor shift."
    if windows.filter(
        kind=InstructorWindow.Kind.LEAVE, starts_at__lt=ends_at, ends_at__gt=starts_at,
    ).exists():
        return "The instructor is on leave during this lesson."

    overlaps = overlapping_bookings(starts_at, ends_at).filter(
        Q(learner_id=enrollment.learner_id) | Q(instructor=instructor) | Q(vehicle=vehicle),
    )
    if booking is not None:
        overlaps = overlaps.exclude(pk=booking.pk)
    if overlaps.exists():
        return "The learner, instructor, or vehicle already has a booking during this lesson."
    if booking is None and remaining_lessons(enrollment) <= 0:
        return "The enrollment has no lesson credits available."
    return None


def record_event(booking, actor, kind):
    BookingEvent.objects.create(
        booking=booking, actor=actor, kind=kind, instructor=booking.instructor,
        vehicle=booking.vehicle, starts_at=booking.starts_at, ends_at=booking.ends_at,
    )


def ensure_mutable(booking):
    if booking.cancelled_at is not None or booking.starts_at <= timezone.now():
        raise SchedulingConflict("Only upcoming, confirmed bookings can be changed.")


@transaction.atomic
def reserve(*, enrollment, instructor, vehicle, starts_at, ends_at, actor, booking_id=None):
    booking = None
    previous_instructor_user_id = None
    instructor_ids = {instructor.pk}
    vehicle_ids = {vehicle.pk}
    if booking_id is not None:
        booking = Booking.objects.select_for_update().get(pk=booking_id)
        ensure_mutable(booking)
        enrollment = booking.enrollment
        previous_instructor_user_id = booking.instructor.user_id
        instructor_ids.add(booking.instructor_id)
        vehicle_ids.add(booking.vehicle_id)

    # Keep the same row lock order across creates and moves.
    enrollment = Enrollment.objects.select_for_update().get(pk=enrollment.pk)
    Learner.objects.select_for_update().get(pk=enrollment.learner_id)
    instructors = {
        item.pk: item for item in Instructor.objects.select_for_update().filter(pk__in=instructor_ids).order_by("pk")
    }
    vehicles = {
        item.pk: item for item in Vehicle.objects.select_for_update().filter(pk__in=vehicle_ids).order_by("pk")
    }
    slot = {
        "instructor": instructors[instructor.pk], "vehicle": vehicles[vehicle.pk],
        "starts_at": starts_at, "ends_at": ends_at,
    }
    if booking and all(getattr(booking, field) == value for field, value in slot.items()):
        return booking
    if message := availability_conflict(enrollment, **slot, booking=booking):
        raise SchedulingConflict(message)

    try:
        with transaction.atomic():
            if booking:
                for field, value in slot.items():
                    setattr(booking, field, value)
                booking.save(update_fields=tuple(slot))
            else:
                booking = Booking.objects.create(
                    enrollment=enrollment, learner_id=enrollment.learner_id, created_by=actor, **slot,
                )
                EntitlementEntry.objects.create(
                    enrollment=enrollment, booking=booking, actor=actor,
                    kind=EntitlementEntry.Kind.BOOKING, lessons=-1,
                )
                record_event(booking, actor, BookingEvent.Kind.CREATED)
                Notification.record_booking_change(booking, Notification.Kind.BOOKED)
                return booking
    except IntegrityError as exc:
        constraint = getattr(getattr(exc.__cause__, "diag", None), "constraint_name", None)
        if constraint in {"schedule_no_instructor_overlap", "schedule_no_vehicle_overlap", "schedule_no_learner_overlap"}:
            raise SchedulingConflict("That lesson time is no longer available.") from exc
        raise

    record_event(booking, actor, BookingEvent.Kind.RESCHEDULED)
    Notification.record_booking_change(booking, Notification.Kind.MOVED, previous_instructor_user_id)
    return booking


@transaction.atomic
def cancel(booking_id, actor):
    booking = Booking.objects.select_for_update().get(pk=booking_id)
    if booking.cancelled_at is not None:
        return booking
    ensure_mutable(booking)
    enrollment = Enrollment.objects.select_for_update().get(pk=booking.enrollment_id)
    booking.cancelled_at = timezone.now()
    booking.save(update_fields=["cancelled_at"])
    EntitlementEntry.objects.create(
        enrollment=enrollment, booking=booking, actor=actor,
        kind=EntitlementEntry.Kind.CANCELLATION, lessons=1,
    )
    record_event(booking, actor, BookingEvent.Kind.CANCELLED)
    Notification.record_booking_change(booking, Notification.Kind.CANCELLED)
    return booking


@transaction.atomic
def grant_lessons(enrollment, actor, request_id, lessons, reason):
    enrollment = Enrollment.objects.select_for_update().get(pk=enrollment.pk)
    entry, created = EntitlementEntry.objects.get_or_create(
        pk=request_id,
        defaults={
            "enrollment": enrollment, "actor": actor, "kind": EntitlementEntry.Kind.MANUAL_GRANT,
            "lessons": lessons, "reason": reason,
        },
    )
    if not created and (
        entry.enrollment_id, entry.actor_id, entry.kind, entry.lessons, entry.reason
    ) != (enrollment.pk, actor.pk, EntitlementEntry.Kind.MANUAL_GRANT, lessons, reason):
        raise ValidationError({"request_id": "This request ID has already been used."})
    return entry, created
