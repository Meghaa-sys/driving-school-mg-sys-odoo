from rest_framework import serializers
from school.models import LearnerInsight, LessonSlot


class LessonSerializer(serializers.ModelSerializer):
    learner_name = serializers.CharField(source='learner.name', read_only=True, allow_null=True)
    learner_phone = serializers.CharField(source='learner.phone', read_only=True, allow_null=True)
    course_name = serializers.CharField(source='learner.course.name', read_only=True, allow_null=True)
    insight = serializers.CharField(read_only=True, allow_null=True)

    class Meta:
        model = LessonSlot
        fields = ['id', 'learner_name', 'learner_phone', 'course_name', 'lesson_date',
                  'start_time', 'end_time', 'status', 'progress_note', 'insight']
        read_only_fields = fields


class LessonFilterSerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    status = serializers.ChoiceField(choices=LessonSlot._meta.get_field('status').choices, required=False)


class InsightSerializer(serializers.Serializer):
    insight = serializers.CharField(allow_blank=True, max_length=LearnerInsight._meta.get_field('note').max_length)

    def validate(self, attrs):
        if set(self.initial_data) != {'insight'}:
            raise serializers.ValidationError('Provide only the insight.')
        return attrs


class ProgressSerializer(serializers.Serializer):
    progress_note = serializers.CharField(allow_blank=True, max_length=4000, trim_whitespace=False)

    def validate(self, attrs):
        if set(self.initial_data) != {'progress_note'}:
            raise serializers.ValidationError('Provide only progress_note.')
        return attrs
