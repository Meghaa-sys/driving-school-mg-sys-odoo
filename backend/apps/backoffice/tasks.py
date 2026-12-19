from datetime import timedelta

from celery import shared_task
from django.core.management import call_command
from django.db import transaction
from django.utils import timezone

from apps.scheduling.models import Booking

from .models import Notification


@shared_task(ignore_result=True)
def remove_expired_tokens():
    call_command("flushexpiredtokens")


@shared_task(ignore_result=True)
def remind_upcoming_lessons():
    now = timezone.now()
    upcoming = Booking.objects.filter(
        cancelled_at__isnull=True, starts_at__gt=now, starts_at__lte=now + timedelta(hours=24),
    ).values_list("pk", flat=True)
    for booking_id in upcoming.iterator():
        with transaction.atomic():
            booking = Booking.objects.select_for_update().get(pk=booking_id)
            if booking.cancelled_at is not None or not timezone.now() < booking.starts_at <= now + timedelta(hours=24):
                continue
            for recipient in {booking.learner.user_id, booking.instructor.user_id}:
                Notification.objects.get_or_create(
                    recipient_id=recipient, booking=booking,
                    scheduled_for=booking.starts_at, kind=Notification.Kind.REMINDER,
                )
