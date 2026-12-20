from decimal import Decimal
from django.db import transaction
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Sum, Value, DecimalField, Exists, OuterRef
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework import serializers, viewsets, mixins, filters, status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Course, Instructor, Learner, LessonSlot, Payment, SchoolLogin
from .serializers import CourseSerializer, InstructorSerializer, LearnerSerializer, SlotSerializer, AssignmentSerializer, PaymentSerializer
from .responses import EnvelopeMixin
from .scheduling import book_slot, complete_lesson, conflict, validate_booking, validate_slot

ZERO = Decimal('0.00')
def paid_for(learner): return learner.payments.aggregate(total=Sum('amount'))['total'] or ZERO
def totals():
    # Both totals come from one statement, even during concurrent payments.
    amounts = Learner.objects.annotate(
        paid=Coalesce(Sum('payments__amount'), Value(ZERO), output_field=DecimalField())
    ).aggregate(revenue=Sum('paid'), fees=Sum('course__fee'))
    revenue, fees = amounts['revenue'] or ZERO, amounts['fees'] or ZERO
    return {'total_revenue': str(revenue), 'outstanding_fees': str(fees - revenue)}

class SoftDeleteViewSet(EnvelopeMixin, viewsets.ModelViewSet):
    def destroy(self, request, *args, **kwargs):
        obj = self.get_object(); obj.is_active = False; obj.save(update_fields=['is_active'])
        return Response({'id': str(obj.pk), 'is_active': False})

class CourseViewSet(SoftDeleteViewSet):
    queryset = Course.objects.order_by('name', 'pk')
    serializer_class = CourseSerializer
    def perform_update(self, serializer):
        with transaction.atomic():
            course = Course.objects.select_for_update().get(pk=self.get_object().pk)
            fee = serializer.validated_data.get('fee', course.fee)
            if Learner.objects.filter(course=course).annotate(paid=Sum('payments__amount')).filter(paid__gt=fee).exists():
                raise ValidationError({'fee': 'Fee cannot be less than payments already recorded.'})
            serializer.instance = course
            serializer.save()

def save_person(serializer, locked):
    if locked.user_id and serializer.validated_data.get('email', locked.email) != locked.email:
        raise ValidationError({'email': 'Unlink the account before changing its email.'})
    # A concurrent link or unlink must not be overwritten by a stale form.
    serializer.instance = locked
    serializer.save()


def with_login(queryset):
    return queryset.annotate(has_password=Exists(SchoolLogin.objects.filter(profile_id=OuterRef('user_id'))))


class InstructorViewSet(SoftDeleteViewSet):
    queryset = with_login(Instructor.objects.order_by('name', 'pk'))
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
    @transaction.atomic
    def perform_create(self, serializer):
        course = Course.objects.select_for_update().get(pk=serializer.validated_data['course'].pk)
        if not course.is_active:
            raise ValidationError({'course': 'Course must be active.'})
        serializer.save(course=course)

    def get_queryset(self):
        search = self.request.query_params.get('search', '')
        if len(search) > 100 or len(search.split()) > 10:
            raise ValidationError({'search': 'Use at most 100 characters and 10 words.'})
        qs = with_login(Learner.objects.select_related('course','instructor')).annotate(total_paid=Coalesce(Sum('payments__amount'), Value(ZERO), output_field=DecimalField(max_digits=12, decimal_places=2))).order_by('name', 'pk')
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
            if learner.course_id != target.pk and learner.slots.filter(status__in=['booked', 'completed']).exists():
                raise ValidationError({'course': 'Cannot transfer a learner with booked or completed lessons.'})
            course = Course.objects.get(pk=target.pk)
            if not course.is_active and course.pk != learner.course_id: raise ValidationError({'course': 'Course must be active.'})
            if paid_for(learner) > course.fee: raise ValidationError({'course': 'Course fee is less than payments already recorded.'})
            save_person(serializer, learner)
    @action(detail=True, methods=['get'])
    def payments(self, request, pk=None):
        learner = self.get_object()
        qs = learner.payments.select_related('learner').order_by('-payment_date', '-created_at', 'pk')
        page = self.paginate_queryset(qs)
        return Response({'total_paid': str(learner.total_paid), 'balance': str(learner.course.fee - learner.total_paid), 'payments': self.get_paginated_response(PaymentSerializer(page, many=True).data).data})
    @action(detail=True, methods=['get'])
    def lessons(self, request, pk=None):
        return slot_list(self, self.get_object().slots.select_related('instructor', 'learner').order_by('-lesson_date', 'start_time'))

def slot_list(view, qs):
    page = view.paginate_queryset(qs)
    return view.get_paginated_response(SlotSerializer(page, many=True).data)

class SlotViewSet(EnvelopeMixin, viewsets.ModelViewSet):
    queryset = LessonSlot.objects.select_related('instructor','learner').order_by('lesson_date', 'start_time', 'pk')
    serializer_class = SlotSerializer
    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        for name, field in [('date', serializers.DateField()), ('instructor', serializers.UUIDField()),
                            ('status', serializers.ChoiceField(choices=LessonSlot._meta.get_field('status').choices))]:
            if name in params:
                try:
                    value = field.run_validation(params[name])
                except ValidationError as exc:
                    raise ValidationError({name: exc.detail})
                qs = qs.filter(**{'lesson_date' if name == 'date' else name: value})
        return qs
    @transaction.atomic
    def save_slot(self, serializer):
        # Match book_slot's lock order so creation and booking succeed or fail together.
        fields = serializer.validated_data
        old = serializer.instance
        learner = fields.get('learner')
        if learner:
            learner = Learner.objects.select_for_update().get(pk=learner.pk)
        instructor_id = fields['instructor'].pk if 'instructor' in fields else old.instructor_id
        ids = {instructor_id, old.instructor_id} if old else {instructor_id}
        instructors = {i.pk: i for i in Instructor.objects.select_for_update().filter(pk__in=ids).order_by('pk')}
        instructor = instructors[instructor_id]
        if not instructor.is_active:
            raise ValidationError({'instructor': 'Instructor must be active.'})
        if old:
            slot = get_object_or_404(LessonSlot.objects.select_for_update(), pk=old.pk)
            if slot.instructor_id != old.instructor_id:
                raise ValidationError('Slot changed; retry the request.')
            if slot.status != 'available':
                raise ValidationError('Only available slots can be edited.')
            serializer.instance = slot
        else:
            slot = LessonSlot()
        for field, value in fields.items():
            setattr(slot, field, value)
        slot.instructor = instructor
        validate_slot(slot)
        if conflict(instructor.slots.all(), slot, exclude=slot.pk):
            raise ValidationError('This instructor already has a lesson during this time.')
        if learner:
            validate_booking(slot, learner)
        serializer.save(instructor=instructor, learner=learner, status='booked' if learner else 'available')

    def perform_create(self, serializer):
        self.save_slot(serializer)

    def perform_update(self, serializer):
        self.save_slot(serializer)
    def destroy(self, request, *args, **kwargs):
        with transaction.atomic():
            slot = get_object_or_404(LessonSlot.objects.select_for_update(), pk=self.get_object().pk)
            if slot.learner_id or slot.status not in ('available', 'cancelled'): raise ValidationError('Only unbooked slots can be deleted.')
            slot.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    @action(detail=True, methods=['post'], url_path='assign-learner')
    def assign_learner(self, request, pk=None):
        data = AssignmentSerializer(data=request.data); data.is_valid(raise_exception=True)
        slot = book_slot(data.validated_data['learner'].pk, pk)
        return Response(self.get_serializer(slot).data)

    @action(detail=True, methods=['patch'])
    def complete(self, request, pk=None):
        if request.data:
            raise ValidationError('No fields are accepted.')
        return Response(self.get_serializer(complete_lesson(self.get_queryset(), pk)).data)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        with transaction.atomic():
            slot = get_object_or_404(LessonSlot.objects.select_for_update(), pk=self.get_object().pk)
            if slot.status == 'completed': raise ValidationError('Completed lessons cannot be cancelled.')
            slot.status = 'cancelled'; slot.save(update_fields=['status','updated_at'])
        return Response(self.get_serializer(slot).data)

class PaymentViewSet(EnvelopeMixin, mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Payment.objects.select_related('learner').order_by('-payment_date', '-created_at', 'pk')
    serializer_class = PaymentSerializer
    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        if 'learner' in params:
            qs = qs.filter(learner_id=serializers.UUIDField().run_validation(params['learner']))
        if 'payment_method' in params:
            method = serializers.ChoiceField(choices=Payment._meta.get_field('payment_method').choices)
            qs = qs.filter(payment_method=method.run_validation(params['payment_method']))
        return qs

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        key = request.headers.get('Idempotency-Key')
        if key is not None:
            key = serializers.UUIDField().run_validation(key)
        original = data['learner']
        course = Course.objects.select_for_update().get(pk=original.course_id)
        learner = Learner.objects.select_for_update().get(pk=original.pk)
        if learner.course_id != original.course_id:
            raise ValidationError('Learner changed. Refresh and retry.')
        if key:
            previous = Payment.objects.filter(request_id=key).first()
            if previous:
                if any(getattr(previous, field) != value for field, value in data.items()):
                    raise ValidationError('Payment reference already used for different details.')
                return Response(self.get_serializer(previous).data)
        elif Payment.objects.filter(**data).exists():
            # Older clients cannot distinguish a retry from an identical instalment.
            raise ValidationError('Matching payment already recorded. Check history before recording another payment.')
        if paid_for(learner) + data['amount'] > course.fee:
            raise ValidationError({'amount': 'Payment exceeds the outstanding course fee.'})
        serializer.save(learner=learner, request_id=key)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'])
    def summary(self, request): return Response(totals())

class Dashboard(EnvelopeMixin, APIView):
    def get(self, request):
        today = timezone.localdate()
        data = {'total_learners': Learner.objects.count(), 'active_learners': Learner.objects.filter(is_active=True).count(), 'total_instructors': Instructor.objects.count(), 'active_instructors': Instructor.objects.filter(is_active=True).count(), 'total_courses': Course.objects.count(), 'todays_lessons': LessonSlot.objects.filter(lesson_date=today, status='booked').count(), 'upcoming_lessons': LessonSlot.objects.filter(lesson_date__gt=today, status='booked').count(), 'completed_lessons': LessonSlot.objects.filter(status='completed').count()}
        data.update(totals())
        return Response(data)
