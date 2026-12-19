from rest_framework import serializers

from apps.accounts.models import User
from .models import Course, Enrollment, GuardianLink, Learner


class LearnerSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(role=User.Role.LEARNER))

    class Meta:
        model = Learner
        fields = ("id", "user", "created_at")
        read_only_fields = ("id", "created_at")
        extra_kwargs = {"user": {"validators": []}}

    def validate_user(self, user):
        if self.instance and self.instance.user_id != user.pk:
            raise serializers.ValidationError("A learner profile cannot be reassigned.")
        if Learner.objects.filter(user=user).exclude(pk=getattr(self.instance, "pk", None)).exists():
            raise serializers.ValidationError("This user already has a learner profile.")
        return user


class CourseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Course
        fields = ("id", "name", "description", "is_active", "included_lessons", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")


class GuardianLinkSerializer(serializers.ModelSerializer):
    guardian = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(role=User.Role.PARENT))

    class Meta:
        model = GuardianLink
        fields = ("id", "guardian", "learner", "created_by", "created_at")
        read_only_fields = ("id", "created_by", "created_at")
        validators = []


class EnrollmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Enrollment
        fields = ("id", "learner", "course", "course_name", "course_description", "created_by", "created_at")
        read_only_fields = ("id", "course_name", "course_description", "created_by", "created_at")
