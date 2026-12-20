from decimal import Decimal
from rest_framework import serializers
from django.db.models import Sum
from .models import Course, Instructor, Learner, LessonSlot, Payment

class CourseSerializer(serializers.ModelSerializer):
    fee = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0'))
    duration = serializers.IntegerField(min_value=1)
    total_lessons = serializers.IntegerField(min_value=1)
    class Meta:
        model = Course
        fields = '__all__'

class PersonSerializer(serializers.ModelSerializer):
    has_password = serializers.BooleanField(read_only=True, default=False)

    def validate_phone(self, value):
        digits = value.translate(str.maketrans('', '', ' ()-')).removeprefix('+')
        if not digits.isascii() or not digits.isdigit() or not 7 <= len(digits) <= 15:
            if self.instance and self.instance.phone == value:
                return value
            raise serializers.ValidationError('Enter a phone number with 7 to 15 digits.')
        return value


class InstructorSerializer(PersonSerializer):
    class Meta:
        model = Instructor
        exclude = ['self_link_blocked']
        read_only_fields = ['user_id']

class LearnerSerializer(PersonSerializer):
    def validate_instructor(self, value):
        if value and not value.is_active and (not self.instance or self.instance.instructor_id != value.pk):
            raise serializers.ValidationError('Choose an active instructor.')
        return value

    course_name = serializers.CharField(source='course.name', read_only=True)
    instructor_name = serializers.CharField(source='instructor.name', read_only=True, allow_null=True)
    total_paid = serializers.SerializerMethodField()
    balance = serializers.SerializerMethodField()
    class Meta:
        model = Learner
        exclude = ['self_link_blocked']
        read_only_fields = ['user_id']
    def validate_course(self, value):
        if not value.is_active and (not self.instance or self.instance.course_id != value.id):
            raise serializers.ValidationError('Course must be active.')
        return value
    def get_total_paid(self, obj):
        total = getattr(obj, 'total_paid', None)
        if total is None: total = obj.payments.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
        return str(total)
    def get_balance(self, obj): return str(obj.course.fee - Decimal(self.get_total_paid(obj)))

class SlotSerializer(serializers.ModelSerializer):
    learner = serializers.PrimaryKeyRelatedField(queryset=Learner.objects.filter(is_active=True),
                                                required=False, allow_null=True)
    instructor_name = serializers.CharField(source='instructor.name', read_only=True)
    learner_name = serializers.CharField(source='learner.name', read_only=True, allow_null=True)
    class Meta:
        model = LessonSlot
        fields = '__all__'
        read_only_fields = ['status', 'progress_note']

class AssignmentSerializer(serializers.Serializer):
    learner = serializers.PrimaryKeyRelatedField(queryset=Learner.objects.filter(is_active=True))

class PaymentSerializer(serializers.ModelSerializer):
    learner_name = serializers.CharField(source='learner.name', read_only=True)
    notes = serializers.CharField(max_length=2000, allow_blank=True, required=False, default='')

    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.01'))
    class Meta:
        model = Payment
        exclude = ['request_id']
