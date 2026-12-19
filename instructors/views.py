from django.db import transaction
from django.db.models import OuterRef, Subquery
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from school.models import LearnerInsight, LessonSlot
from school.responses import EnvelopeMixin
from .permissions import IsInstructor
from .serializers import InsightSerializer, LessonFilterSerializer, LessonSerializer, ProgressSerializer


class Dashboard(EnvelopeMixin, APIView):
    permission_classes = [IsInstructor]

    def get(self, request):
        lessons = self.instructor.slots.all()
        today = timezone.localdate()
        return Response({
            'instructor_name': self.instructor.name,
            'todays_lessons': lessons.filter(lesson_date=today, status='booked').count(),
            'upcoming_lessons': lessons.filter(lesson_date__gt=today, status='booked').count(),
            'completed_lessons': lessons.filter(status='completed').count(),
            'total_assigned_learners': self.instructor.learners.count(),
        })


class LessonViewSet(EnvelopeMixin, viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsInstructor]
    serializer_class = LessonSerializer

    def get_queryset(self):
        notes = LearnerInsight.objects.filter(instructor=self.instructor, learner_id=OuterRef('learner_id'))
        qs = (LessonSlot.objects.filter(instructor=self.instructor)
              .select_related('learner__course').annotate(insight=Subquery(notes.values('note'))))
        if self.action == 'list':
            params = LessonFilterSerializer(data=self.request.query_params)
            params.is_valid(raise_exception=True)
            if 'date' in params.validated_data:
                qs = qs.filter(lesson_date=params.validated_data['date'])
            if 'status' in params.validated_data:
                qs = qs.filter(status=params.validated_data['status'])
        return qs.order_by('lesson_date', 'start_time', 'id')

    @action(detail=True, methods=['patch'])
    def complete(self, request, pk=None):
        if request.data:
            raise ValidationError('No fields are accepted.')
        with transaction.atomic():
            lesson = get_object_or_404(self.get_queryset().select_for_update(of=('self',)), pk=pk)
            if lesson.status != 'booked':
                raise ValidationError({'status': 'Only booked lessons can be completed.'})
            lesson.status = 'completed'
            lesson.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer(lesson).data)

    @action(detail=True, methods=['patch'])
    @transaction.atomic
    def insight(self, request, pk=None):
        lesson = get_object_or_404(self.get_queryset().select_for_update(of=('self',)), pk=pk)
        if not lesson.learner_id or lesson.status not in ('booked', 'completed'):
            raise ValidationError('Choose a booked or completed lesson.')
        serializer = InsightSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        note = serializer.validated_data['insight']
        pair = {'instructor': self.instructor, 'learner_id': lesson.learner_id}
        if note:
            LearnerInsight.objects.update_or_create(**pair, defaults={'note': note})
        else:
            LearnerInsight.objects.filter(**pair).delete()
        return Response({'insight': note or None})

    @action(detail=True, methods=['patch'])
    def progress(self, request, pk=None):
        lesson = self.get_object()
        serializer = ProgressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lesson.progress_note = serializer.validated_data['progress_note']
        lesson.save(update_fields=['progress_note', 'updated_at'])
        return Response(self.get_serializer(lesson).data)
