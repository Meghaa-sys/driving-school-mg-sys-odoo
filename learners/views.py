from datetime import datetime
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from school.models import Learner, LessonSlot
from school.responses import EnvelopeMixin
from school.views import conflict, paid_for
from .permissions import IsLearner
from .serializers import LessonFilterSerializer, LessonSerializer, PaymentSerializer, SlotFilterSerializer, SlotSerializer


class LearnerView(EnvelopeMixin, APIView):
    permission_classes = [IsLearner]


def progress(learner):
    completed = learner.slots.filter(status='completed').count()
    total = learner.course.total_lessons
    return {'total_lessons': total, 'completed_lessons': completed,
            'remaining_lessons': max(total - completed, 0)}


def finances(learner):
    paid = paid_for(learner)
    return {'course_fee': str(learner.course.fee), 'total_paid': str(paid),
            'outstanding_balance': str(learner.course.fee - paid)}


class Dashboard(LearnerView):
    def get(self, request):
        now = timezone.localtime()
        upcoming = self.learner.slots.filter(status='booked').filter(
            Q(lesson_date__gt=now.date()) | Q(lesson_date=now.date(), start_time__gt=now.time())
        ).count()
        return Response({'learner_name': self.learner.name, 'course_name': self.learner.course.name,
                         'upcoming_lessons': upcoming, **progress(self.learner), **finances(self.learner)})


class AvailableSlots(EnvelopeMixin, generics.ListAPIView):
    permission_classes = [IsLearner]
    serializer_class = SlotSerializer

    def get_queryset(self):
        params = SlotFilterSerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        slots = LessonSlot.objects.filter(status='available', instructor__is_active=True).select_related('instructor')
        if 'date' in params.validated_data:
            slots = slots.filter(lesson_date=params.validated_data['date'])
        return slots.order_by('lesson_date', 'start_time', 'id')


class BookSlot(LearnerView):
    def post(self, request, pk):
        if request.data:
            raise ValidationError('No fields are accepted.')
        with transaction.atomic():
            # Match the admin assignment lock order: learner, then slot.
            learner = Learner.objects.select_for_update().get(pk=self.learner.pk)
            slot = get_object_or_404(LessonSlot.objects.select_for_update().select_related('instructor'), pk=pk)
            if slot.status != 'available':
                raise ValidationError('Only available slots can be booked.')
            if not learner.is_active or not slot.instructor.is_active:
                raise ValidationError('Learner and instructor must be active.')
            if conflict(LessonSlot.objects.filter(learner=learner), slot):
                raise ValidationError('This learner already has a lesson during this time.')
            slot.learner = learner
            slot.status = 'booked'
            slot.save(update_fields=['learner', 'status', 'updated_at'])
        return Response(LessonSerializer(slot).data)


class CancelSlot(LearnerView):
    def post(self, request, pk):
        if request.data:
            raise ValidationError('No fields are accepted.')
        with transaction.atomic():
            slot = get_object_or_404(LessonSlot.objects.select_for_update().filter(learner=self.learner), pk=pk)
            starts_at = timezone.make_aware(datetime.combine(slot.lesson_date, slot.start_time))
            if slot.status != 'booked' or starts_at <= timezone.now():
                raise ValidationError('Only future booked lessons can be cancelled.')
            slot.status = 'cancelled'
            slot.save(update_fields=['status', 'updated_at'])
        return Response(LessonSerializer(slot).data)


class Lessons(EnvelopeMixin, generics.ListAPIView):
    permission_classes = [IsLearner]
    serializer_class = LessonSerializer

    def get_queryset(self):
        params = LessonFilterSerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        slots = self.learner.slots.select_related('instructor')
        if 'status' in params.validated_data:
            slots = slots.filter(status=params.validated_data['status'])
        return slots.order_by('lesson_date', 'start_time', 'id')


class Progress(LearnerView):
    def get(self, request):
        notes = self.learner.slots.filter(progress_note__isnull=False).exclude(progress_note='').select_related('instructor').order_by('lesson_date', 'start_time', 'id')
        return Response({**progress(self.learner), 'notes': LessonSerializer(notes, many=True).data})


class Payments(LearnerView):
    def get(self, request):
        payments = self.learner.payments.order_by('-payment_date', '-created_at', 'id')
        return Response({**finances(self.learner), 'payments': PaymentSerializer(payments, many=True).data})
