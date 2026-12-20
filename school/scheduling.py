"""Booking and completion rules shared by the three workspaces."""
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404

from .models import Instructor, Learner, LessonSlot


def school_time(slot, clock):
    return timezone.make_aware(datetime.combine(slot.lesson_date, clock))


def validate_slot(slot):
    start = school_time(slot, slot.start_time)
    if school_time(slot, slot.end_time) - start < timedelta(minutes=1):
        raise ValidationError({'end_time': 'Allow at least one minute on the same day.'})
    if start <= timezone.now():
        raise ValidationError({'start_time': 'Choose a future lesson time.'})


def conflict(qs, slot, exclude=None):
    qs = qs.filter(lesson_date=slot.lesson_date, start_time__lt=slot.end_time,
                   end_time__gt=slot.start_time).exclude(status='cancelled')
    if exclude:
        qs = qs.exclude(pk=exclude)
    return qs.exists()


def validate_booking(slot, learner):
    """Call with the learner and instructor locked, before saving a booking."""
    if not learner.is_active or not slot.instructor.is_active:
        raise ValidationError('Learner and instructor must be active.')
    if conflict(learner.slots.all(), slot, exclude=slot.pk):
        raise ValidationError('This learner already has a lesson during this time.')


@transaction.atomic
def book_slot(learner_id, pk, *, user_id=None):
    # Lock in the same order for both API routes. The learner lock also
    # serializes bookings of two different slots and course transfers.
    learners = Learner.objects.select_for_update()
    if user_id is not None:
        learners = learners.filter(user_id=user_id)
    learner = get_object_or_404(learners, pk=learner_id)
    teacher_id = get_object_or_404(LessonSlot.objects.only('instructor_id'), pk=pk).instructor_id
    teacher = Instructor.objects.select_for_update().get(pk=teacher_id)
    slot = get_object_or_404(LessonSlot.objects.select_for_update(), pk=pk)
    if slot.instructor_id != teacher.pk:
        raise ValidationError('Instructor changed. Refresh the schedule.')
    slot.instructor = teacher
    if slot.status != 'available':
        raise ValidationError('Only available slots can be booked.')
    validate_slot(slot)
    validate_booking(slot, learner)
    slot.learner = learner
    slot.status = 'booked'
    slot.save(update_fields=['learner', 'status', 'updated_at'])
    return slot


@transaction.atomic
def complete_lesson(queryset, pk):
    # Caller supplies the role-scoped queryset. Avoid locking nullable joins.
    lesson = get_object_or_404(queryset.select_for_update(of=('self',)), pk=pk)
    if lesson.status != 'booked':
        raise ValidationError({'status': 'Only booked lessons can be completed.'})
    if school_time(lesson, lesson.end_time) > timezone.now():
        raise ValidationError('Wait until the scheduled end time to complete this lesson.')
    lesson.status = 'completed'
    lesson.save(update_fields=['status', 'updated_at'])
    return lesson
