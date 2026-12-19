from django.core import signing
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Assessment, Attendance, Booking
from .services import SchedulingConflict


TOKEN_SALT = "firstgear.lesson.attendance"
TOKEN_LIFETIME_SECONDS = 120


def ensure_check_in_open(booking):
    now = timezone.now()
    if booking.cancelled_at is not None or not booking.starts_at <= now < booking.ends_at:
        raise SchedulingConflict("Check-in is open during a confirmed lesson.")


def issue_token(booking):
    ensure_check_in_open(booking)
    return signing.dumps(str(booking.pk), salt=TOKEN_SALT)


@transaction.atomic
def check_in(booking_id, token):
    booking = Booking.objects.select_for_update().get(pk=booking_id)
    try:
        token_booking = signing.loads(token, salt=TOKEN_SALT, max_age=TOKEN_LIFETIME_SECONDS)
    except signing.BadSignature as exc:
        raise ValidationError({"token": "The attendance code is invalid or has expired."}) from exc
    if token_booking != str(booking.pk):
        raise ValidationError({"token": "The attendance code is for a different lesson."})
    ensure_check_in_open(booking)
    return Attendance.objects.get_or_create(booking=booking)


@transaction.atomic
def assess(booking_id, recorded_by, score, notes):
    booking = Booking.objects.select_for_update().get(pk=booking_id)
    if not Attendance.objects.filter(booking=booking).exists():
        raise SchedulingConflict("Record attendance before assessing the lesson.")
    assessment, created = Assessment.objects.get_or_create(
        booking=booking, defaults={"recorded_by": recorded_by, "score": score, "notes": notes},
    )
    if not created:
        raise SchedulingConflict("This lesson already has an assessment.")
    return assessment
