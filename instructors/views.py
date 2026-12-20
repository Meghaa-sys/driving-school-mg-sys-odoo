from django.db import transaction
from django.db.models import OuterRef, Q, Subquery
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from school.models import Learner, LearnerInsight, LessonSlot
from school.responses import EnvelopeMixin
from school.scheduling import complete_lesson
from .permissions import IsInstructor
from .serializers import InsightSerializer, LessonFilterSerializer, LessonSerializer, ProgressSerializer


class Dashboard(EnvelopeMixin, APIView):
    permission_classes = [IsInstructor]

    def get(self, request):
        lessons = self.instructor.slots.all()
        now = timezone.localtime()
        today = now.date()
        # A lesson can be booked with someone other than the primary instructor.
        # Show that booking without changing the learner's primary assignment.
        upcoming = lessons.filter(status='booked').filter(
            Q(lesson_date__gt=today) | Q(lesson_date=today, end_time__gt=now.time())
        ).order_by('lesson_date', 'start_time', 'id')
        next_lesson = {}
        for slot in upcoming.values('learner_id', 'lesson_date', 'start_time', 'end_time'):
            next_lesson.setdefault(slot.pop('learner_id'), slot)
        learners = Learner.objects.filter(
            Q(instructor=self.instructor) | Q(pk__in=next_lesson.keys())
        ).select_related('course').order_by('name', 'pk')
        roster = [{
            'id': learner.pk, 'name': learner.name, 'course_name': learner.course.name,
            'assigned': learner.instructor_id == self.instructor.pk,
            'next_lesson': next_lesson.get(learner.pk),
        } for learner in learners]
        return Response({
            'instructor_name': self.instructor.name,
            'todays_lessons': lessons.filter(lesson_date=today, status='booked').count(),
            'upcoming_lessons': lessons.filter(lesson_date__gt=today, status='booked').count(),
            'completed_lessons': lessons.filter(status='completed').count(),
            'total_assigned_learners': sum(row['assigned'] for row in roster),
            'learners': roster,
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
        lesson = complete_lesson(self.get_queryset(), pk)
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
        if not lesson.learner_id or lesson.status not in ('booked', 'completed'):
            raise ValidationError('Choose a booked or completed lesson.')
        serializer = ProgressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lesson.progress_note = serializer.validated_data['progress_note']
        lesson.save(update_fields=['progress_note', 'updated_at'])
        return Response(self.get_serializer(lesson).data)
