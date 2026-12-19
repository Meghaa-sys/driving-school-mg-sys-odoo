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

class InstructorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Instructor
        exclude = ['self_link_blocked']
        read_only_fields = ['user_id']

class LearnerSerializer(serializers.ModelSerializer):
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
    def validate(self, attrs):
        if self.instance and 'course' in attrs:
            paid = self.instance.payments.aggregate(total=Sum('amount'))['total'] or Decimal('0')
            if paid > attrs['course'].fee: raise serializers.ValidationError({'course': 'Course fee is less than payments already recorded.'})
        return attrs
    def get_total_paid(self, obj):
        total = getattr(obj, 'total_paid', None)
        if total is None: total = obj.payments.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
        return str(total)
    def get_balance(self, obj): return str(obj.course.fee - Decimal(self.get_total_paid(obj)))

class SlotSerializer(serializers.ModelSerializer):
    instructor_name = serializers.CharField(source='instructor.name', read_only=True)
    learner_name = serializers.CharField(source='learner.name', read_only=True, allow_null=True)
    class Meta:
        model = LessonSlot
        fields = '__all__'
        read_only_fields = ['status', 'learner', 'progress_note']
    def validate(self, attrs):
        start = attrs.get('start_time', getattr(self.instance, 'start_time', None))
        end = attrs.get('end_time', getattr(self.instance, 'end_time', None))
        if start and end and end <= start: raise serializers.ValidationError({'end_time': 'End time must be later than start time.'})
        return attrs

class AssignmentSerializer(serializers.Serializer):
    learner = serializers.PrimaryKeyRelatedField(queryset=Learner.objects.filter(is_active=True))

class PaymentSerializer(serializers.ModelSerializer):
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.01'))
    class Meta:
        model = Payment
        fields = '__all__'
