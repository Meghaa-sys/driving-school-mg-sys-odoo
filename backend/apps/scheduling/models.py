import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Instructor(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    courses = models.ManyToManyField("training.Course", blank=True, related_name="qualified_instructors")

    class Meta:
        ordering = ("id",)


class Vehicle(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    registration = models.CharField(max_length=32, unique=True)
    label = models.CharField(max_length=120)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("registration",)


class InstructorWindow(models.Model):
    class Kind(models.TextChoices):
        SHIFT = "shift", "Shift"
        LEAVE = "leave", "Leave"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    instructor = models.ForeignKey(Instructor, on_delete=models.PROTECT, related_name="windows")
    kind = models.CharField(max_length=5, choices=Kind.choices)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()

    class Meta:
        ordering = ("starts_at", "id")
        indexes = [models.Index(fields=("instructor", "kind", "starts_at"))]
        constraints = [
            models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")), name="schedule_window_order"),
            models.CheckConstraint(condition=Q(kind__in=["shift", "leave"]), name="schedule_window_kind"),
        ]


class Booking(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    enrollment = models.ForeignKey("training.Enrollment", on_delete=models.PROTECT, related_name="bookings")
    learner = models.ForeignKey("training.Learner", on_delete=models.PROTECT, related_name="bookings")
    instructor = models.ForeignKey(Instructor, on_delete=models.PROTECT, related_name="bookings")
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="bookings")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("starts_at", "id")
        constraints = [
            models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")), name="schedule_booking_order"),
        ]


class BookingEvent(models.Model):
    class Kind(models.TextChoices):
        CREATED = "created", "Created"
        RESCHEDULED = "rescheduled", "Rescheduled"
        CANCELLED = "cancelled", "Cancelled"

    booking = models.ForeignKey(Booking, on_delete=models.PROTECT, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=11, choices=Kind.choices)
    instructor = models.ForeignKey(Instructor, on_delete=models.PROTECT)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("id",)


class EntitlementEntry(models.Model):
    class Kind(models.TextChoices):
        COURSE_GRANT = "course_grant", "Course grant"
        MANUAL_GRANT = "manual_grant", "Manual grant"
        BOOKING = "booking", "Booking"
        CANCELLATION = "cancellation", "Cancellation"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    enrollment = models.ForeignKey("training.Enrollment", on_delete=models.PROTECT, related_name="lesson_entries")
    booking = models.ForeignKey(Booking, on_delete=models.PROTECT, null=True, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12, choices=Kind.choices)
    lessons = models.IntegerField()
    reason = models.CharField(max_length=250, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(kind__in=["course_grant", "manual_grant"], booking__isnull=True, lessons__gt=0)
                    | Q(kind="booking", booking__isnull=False, lessons=-1)
                    | Q(kind="cancellation", booking__isnull=False, lessons=1)
                ),
                name="schedule_entitlement_entry_valid",
            ),
            models.UniqueConstraint(
                fields=("booking", "kind"), condition=Q(booking__isnull=False), name="schedule_booking_entry_once",
            ),
            models.UniqueConstraint(
                fields=("enrollment",), condition=Q(kind="course_grant"), name="schedule_course_grant_once",
            ),
        ]


class Attendance(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.PROTECT, related_name="attendance")
    checked_in_at = models.DateTimeField(auto_now_add=True)


class Assessment(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.PROTECT, related_name="assessment")
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    score = models.PositiveSmallIntegerField()
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(score__lte=100), name="schedule_assessment_score_range")]
