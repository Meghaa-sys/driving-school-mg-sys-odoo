from decimal import Decimal
from django.db import transaction
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Sum, Value, DecimalField
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework import viewsets, mixins, filters, status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Course, Instructor, Learner, LessonSlot, Payment
from .serializers import CourseSerializer, InstructorSerializer, LearnerSerializer, SlotSerializer, AssignmentSerializer, PaymentSerializer
from .responses import EnvelopeMixin

ZERO = Decimal('0.00')
def paid_for(learner): return learner.payments.aggregate(total=Sum('amount'))['total'] or ZERO
def totals():
    revenue = Payment.objects.aggregate(total=Sum('amount'))['total'] or ZERO
    fees = Learner.objects.aggregate(total=Sum('course__fee'))['total'] or ZERO
    return {'total_revenue': str(revenue), 'outstanding_fees': str(fees - revenue)}

class SoftDeleteViewSet(EnvelopeMixin, viewsets.ModelViewSet):
    def destroy(self, request, *args, **kwargs):
        obj = self.get_object(); obj.is_active = False; obj.save(update_fields=['is_active'])
        return Response({'id': str(obj.pk), 'is_active': False})

class CourseViewSet(SoftDeleteViewSet):
    queryset = Course.objects.order_by('name')
    serializer_class = CourseSerializer
    def perform_update(self, serializer):
        with transaction.atomic():
            course = Course.objects.select_for_update().get(pk=self.get_object().pk)
            fee = serializer.validated_data.get('fee', course.fee)
            for learner in Learner.objects.filter(course=course):
                if paid_for(learner) > fee: raise ValidationError({'fee': 'Fee cannot be less than payments already recorded.'})
            serializer.save()

def save_person(serializer, locked):
    if locked.user_id and serializer.validated_data.get('email', locked.email) != locked.email:
        raise ValidationError({'email': 'Unlink the account before changing its email.'})
    # A concurrent link or unlink must not be overwritten by a stale form.
    serializer.instance = locked
    serializer.save()


class InstructorViewSet(SoftDeleteViewSet):
    queryset = Instructor.objects.order_by('name')
    serializer_class = InstructorSerializer

    @transaction.atomic
    def perform_update(self, serializer):
        save_person(serializer, Instructor.objects.select_for_update().get(pk=serializer.instance.pk))

    @action(detail=True, methods=['get'])
    def lessons(self, request, pk=None):
        return slot_list(self, self.get_object().slots.select_related('instructor', 'learner').order_by('-lesson_date', 'start_time'))

class LearnerViewSet(SoftDeleteViewSet):
    serializer_class = LearnerSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ['name', 'phone']
    def get_queryset(self):
        qs = Learner.objects.select_related('course','instructor').annotate(total_paid=Coalesce(Sum('payments__amount'), Value(ZERO), output_field=DecimalField(max_digits=12, decimal_places=2))).order_by('name')
        if self.request.query_params.get('course'):
            try: qs = qs.filter(course_id=self.request.query_params['course'])
            except (ValueError, TypeError, DjangoValidationError): raise ValidationError({'course': 'Invalid value.'})
        active = self.request.query_params.get('is_active')
        if active is not None:
            if active.lower() not in ('true','false'): raise ValidationError({'is_active': 'Use true or false.'})
            qs = qs.filter(is_active=active.lower() == 'true')
        return qs
    def perform_update(self, serializer):
        with transaction.atomic():
            original = Learner.objects.get(pk=self.get_object().pk)
            target = serializer.validated_data.get('course', original.course)
            course_ids = sorted({original.course_id, target.pk}, key=str)
            list(Course.objects.select_for_update().filter(pk__in=course_ids).order_by('pk'))
            learner = Learner.objects.select_for_update().get(pk=original.pk)
            if learner.course_id != original.course_id: raise ValidationError('Learner changed; retry the request.')
            course = Course.objects.get(pk=target.pk)
            if not course.is_active and course.pk != learner.course_id: raise ValidationError({'course': 'Course must be active.'})
            if paid_for(learner) > course.fee: raise ValidationError({'course': 'Course fee is less than payments already recorded.'})
            save_person(serializer, learner)
    @action(detail=True, methods=['get'])
    def payments(self, request, pk=None):
        learner = self.get_object()
        qs = learner.payments.order_by('-payment_date', '-created_at')
        page = self.paginate_queryset(qs)
        return Response({'total_paid': str(paid_for(learner)), 'balance': str(learner.course.fee - paid_for(learner)), 'payments': self.get_paginated_response(PaymentSerializer(page, many=True).data).data})
    @action(detail=True, methods=['get'])
    def lessons(self, request, pk=None):
        return slot_list(self, self.get_object().slots.select_related('instructor', 'learner').order_by('-lesson_date', 'start_time'))

def slot_list(view, qs):
    page = view.paginate_queryset(qs)
    return view.get_paginated_response(SlotSerializer(page, many=True).data)

def conflict(qs, slot, exclude=None):
    qs = qs.filter(lesson_date=slot.lesson_date, start_time__lt=slot.end_time, end_time__gt=slot.start_time).exclude(status='cancelled')
    if exclude: qs = qs.exclude(pk=exclude)
    return qs.exists()

class SlotViewSet(EnvelopeMixin, viewsets.ModelViewSet):
    queryset = LessonSlot.objects.select_related('instructor','learner').order_by('lesson_date', 'start_time')
    serializer_class = SlotSerializer
    def get_queryset(self):
        qs = super().get_queryset()
        for param, field in [('date','lesson_date'), ('instructor','instructor_id'), ('status','status')]:
            if self.request.query_params.get(param):
                try: qs = qs.filter(**{field: self.request.query_params[param]})
                except (ValueError, TypeError, DjangoValidationError): raise ValidationError({param: 'Invalid value.'})
        return qs
    def perform_create(self, serializer):
        with transaction.atomic():
            instructor = Instructor.objects.select_for_update().get(pk=serializer.validated_data['instructor'].pk)
            if not instructor.is_active: raise ValidationError({'instructor': 'Instructor must be active.'})
            slot = LessonSlot(**serializer.validated_data)
            if conflict(LessonSlot.objects.filter(instructor=instructor), slot): raise ValidationError('This instructor already has a lesson during this time.')
            serializer.save()
    def perform_update(self, serializer):
        with transaction.atomic():
            # Lock all affected instructors in a consistent order before reading the slot.
            old = LessonSlot.objects.get(pk=self.get_object().pk)
            new_instructor = serializer.validated_data.get('instructor', old.instructor)
            ids = sorted({old.instructor_id, new_instructor.pk}, key=str)
            instructors = list(Instructor.objects.select_for_update().filter(pk__in=ids).order_by('pk'))
            slot = LessonSlot.objects.select_for_update().get(pk=old.pk)
            if slot.instructor_id not in ids: raise ValidationError('Slot changed; retry the request.')
            if slot.status != 'available': raise ValidationError('Only available slots can be edited.')
            if not next(i for i in instructors if i.pk == new_instructor.pk).is_active: raise ValidationError({'instructor': 'Instructor must be active.'})
            for field, value in serializer.validated_data.items(): setattr(slot, field, value)
            if slot.end_time <= slot.start_time: raise ValidationError({'end_time': 'End time must be later than start time.'})
            if conflict(LessonSlot.objects.filter(instructor=new_instructor), slot, slot.pk): raise ValidationError('This instructor already has a lesson during this time.')
            serializer.instance = slot; serializer.save()
    def destroy(self, request, *args, **kwargs):
        with transaction.atomic():
            slot = LessonSlot.objects.select_for_update().get(pk=self.get_object().pk)
            if slot.learner_id or slot.status not in ('available', 'cancelled'): raise ValidationError('Only unbooked slots can be deleted.')
            slot.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    @action(detail=True, methods=['post'], url_path='assign-learner')
    def assign_learner(self, request, pk=None):
        data = AssignmentSerializer(data=request.data); data.is_valid(raise_exception=True)
        with transaction.atomic():
            # Lock the learner first, serializing assignments across different slots.
            learner = Learner.objects.select_for_update().get(pk=data.validated_data['learner'].pk)
            slot = LessonSlot.objects.select_for_update().select_related('instructor').get(pk=self.get_object().pk)
            if slot.status != 'available': raise ValidationError('Only available slots can be booked.')
            if not learner.is_active or not slot.instructor.is_active: raise ValidationError('Learner and instructor must be active.')
            if conflict(LessonSlot.objects.filter(learner=learner), slot): raise ValidationError('This learner already has a lesson during this time.')
            slot.learner = learner; slot.status = 'booked'; slot.save(update_fields=['learner','status','updated_at'])
        return Response(self.get_serializer(slot).data)
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        with transaction.atomic():
            slot = LessonSlot.objects.select_for_update().get(pk=self.get_object().pk)
            if slot.status == 'completed': raise ValidationError('Completed lessons cannot be cancelled.')
            slot.status = 'cancelled'; slot.save(update_fields=['status','updated_at'])
        return Response(self.get_serializer(slot).data)

class PaymentViewSet(EnvelopeMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Payment.objects.select_related('learner').order_by('-payment_date', '-created_at')
    serializer_class = PaymentSerializer
    def get_queryset(self):
        qs = super().get_queryset()
        for param, field in [('learner','learner_id'), ('payment_method','payment_method')]:
            if self.request.query_params.get(param):
                try: qs = qs.filter(**{field: self.request.query_params[param]})
                except (ValueError, TypeError, DjangoValidationError): raise ValidationError({param: 'Invalid value.'})
        return qs
    def perform_create(self, serializer):
        with transaction.atomic():
            original = Learner.objects.get(pk=serializer.validated_data['learner'].pk)
            Course.objects.select_for_update().get(pk=original.course_id)
            learner = Learner.objects.select_for_update().select_related('course').get(pk=original.pk)
            if learner.course_id != original.course_id: raise ValidationError('Learner changed; retry the request.')
            if paid_for(learner) + serializer.validated_data['amount'] > learner.course.fee: raise ValidationError({'amount': 'Payment exceeds the outstanding course fee.'})
            serializer.save(learner=learner)
    @action(detail=False, methods=['get'])
    def summary(self, request): return Response(totals())

class Dashboard(EnvelopeMixin, APIView):
    def get(self, request):
        today = timezone.localdate()
        data = {'total_learners': Learner.objects.count(), 'active_learners': Learner.objects.filter(is_active=True).count(), 'total_instructors': Instructor.objects.count(), 'active_instructors': Instructor.objects.filter(is_active=True).count(), 'total_courses': Course.objects.count(), 'todays_lessons': LessonSlot.objects.filter(lesson_date=today, status='booked').count(), 'upcoming_lessons': LessonSlot.objects.filter(lesson_date__gt=today, status='booked').count(), 'completed_lessons': LessonSlot.objects.filter(status='completed').count()}
        data.update(totals())
        return Response(data)
