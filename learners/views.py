from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import generics, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from school.models import Course, Learner, LessonSlot, SchoolLogin
from school.serializers import CourseSerializer
from school.responses import EnvelopeMixin
from school.views import paid_for
from school.scheduling import book_slot, school_time
from rest_framework.pagination import PageNumberPagination
from .permissions import CanBookLessons, IsLearner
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


class Courses(LearnerView):
    permission_classes = [CanBookLessons]

    def get(self, request):
        current = self.learner.course_id if self.learner else None
        courses = Course.objects.filter(Q(is_active=True) | Q(pk=current)).order_by('name', 'pk')
        return Response({'courses': CourseSerializer(courses, many=True).data,
                         'current_course': str(current) if current else None})


class SlotPages(PageNumberPagination):
    page_size_query_param = 'page_size'
    max_page_size = 20


class AvailableSlots(EnvelopeMixin, generics.ListAPIView):
    permission_classes = [CanBookLessons]
    pagination_class = SlotPages
    serializer_class = SlotSerializer

    def get_queryset(self):
        params = SlotFilterSerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        slots = LessonSlot.objects.filter(status='available', instructor__is_active=True).select_related('instructor')
        now = timezone.localtime()
        slots = slots.filter(Q(lesson_date__gt=now.date()) |
                             Q(lesson_date=now.date(), start_time__gt=now.time()))
        if 'date' in params.validated_data:
            slots = slots.filter(lesson_date=params.validated_data['date'])
        return slots.order_by('lesson_date', 'start_time', 'id')


class BookSlot(LearnerView):
    permission_classes = [CanBookLessons]

    @transaction.atomic
    def post(self, request, pk):
        learner = self.learner
        if learner is None:
            if set(request.data) != {'course', 'fee'}:
                raise ValidationError('Select a course and confirm its fee before booking.')
            course_id = serializers.UUIDField().run_validation(request.data['course'])
            fee = serializers.DecimalField(max_digits=10, decimal_places=2).run_validation(request.data['fee'])
            # Serialize first bookings and admin linking for this registration.
            login = get_object_or_404(SchoolLogin.objects.select_for_update(), pk=request.user.pk,
                                      session_digest=request.auth.session_digest)
            if Learner.objects.filter(user_id=login.pk).exists():
                raise ValidationError('Your enrolment changed. Refresh and try again.')
            course = Course.objects.select_for_update().filter(pk=course_id, is_active=True).first()
            if not course or course.fee != fee:
                raise ValidationError('Course availability or fee changed. Refresh and check the course.')
            learner = Learner.objects.create(user_id=login.pk, name=request.user.name, email=login.email,
                                             course=course, joined_date=timezone.localdate(),
                                             phone='', address='', self_link_blocked=True)
        elif request.data:
            raise ValidationError('You are already enrolled. Refresh to book on your current course.')
        slot = book_slot(learner.pk, pk, user_id=request.user.pk)
        return Response(LessonSerializer(slot).data)


class CancelSlot(LearnerView):
    def post(self, request, pk):
        if request.data:
            raise ValidationError('No fields are accepted.')
        with transaction.atomic():
            slot = get_object_or_404(LessonSlot.objects.select_for_update().filter(learner=self.learner), pk=pk)
            starts_at = school_time(slot, slot.start_time)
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


def history(request, queryset, serializer, name):
    pages = PageNumberPagination()
    rows = pages.paginate_queryset(queryset, request)
    return {name: serializer(rows, many=True).data, 'count': pages.page.paginator.count,
            'next': pages.get_next_link(), 'previous': pages.get_previous_link()}


class Progress(LearnerView):
    def get(self, request):
        notes = self.learner.slots.filter(progress_note__isnull=False).exclude(progress_note='').select_related('instructor').order_by('lesson_date', 'start_time', 'id')
        return Response({**progress(self.learner), **history(request, notes, LessonSerializer, 'notes')})


class Payments(LearnerView):
    def get(self, request):
        payments = self.learner.payments.order_by('-payment_date', '-created_at', 'id')
        return Response({**finances(self.learner), **history(request, payments, PaymentSerializer, 'payments')})
