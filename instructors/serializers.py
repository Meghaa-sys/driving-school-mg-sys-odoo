from rest_framework import serializers
from school.models import LessonSlot


class LessonSerializer(serializers.ModelSerializer):
    learner_name = serializers.CharField(source='learner.name', read_only=True, allow_null=True)
    learner_phone = serializers.CharField(source='learner.phone', read_only=True, allow_null=True)
    course_name = serializers.CharField(source='learner.course.name', read_only=True, allow_null=True)

    class Meta:
        model = LessonSlot
        fields = ['id', 'learner_name', 'learner_phone', 'course_name', 'lesson_date',
                  'start_time', 'end_time', 'status', 'progress_note']
        read_only_fields = fields


class LessonFilterSerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    status = serializers.ChoiceField(choices=LessonSlot._meta.get_field('status').choices, required=False)


class ProgressSerializer(serializers.Serializer):
    progress_note = serializers.CharField(allow_blank=True, trim_whitespace=False)

    def validate(self, attrs):
        if set(self.initial_data) != {'progress_note'}:
            raise serializers.ValidationError('Provide only progress_note.')
        return attrs
