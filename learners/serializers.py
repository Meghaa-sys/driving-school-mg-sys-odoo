from rest_framework import serializers
from school.models import LessonSlot, Payment


class SlotSerializer(serializers.ModelSerializer):
    instructor_name = serializers.CharField(source='instructor.name', read_only=True)

    class Meta:
        model = LessonSlot
        fields = ['id', 'instructor_name', 'lesson_date', 'start_time', 'end_time']
        read_only_fields = fields


class LessonSerializer(SlotSerializer):
    class Meta(SlotSerializer.Meta):
        fields = SlotSerializer.Meta.fields + ['status', 'progress_note']
        read_only_fields = fields


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ['id', 'amount', 'payment_date', 'payment_method', 'notes']
        read_only_fields = fields


class SlotFilterSerializer(serializers.Serializer):
    date = serializers.DateField(required=False)


class LessonFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=LessonSlot._meta.get_field('status').choices, required=False)
