from rest_framework import serializers

from apps.accounts.models import User
from apps.training.models import Enrollment

from .models import Assessment, Attendance, Booking, BookingEvent, EntitlementEntry, Instructor, InstructorWindow, Vehicle


class InstructorSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(role=User.Role.INSTRUCTOR, is_active=True))

    class Meta:
        model = Instructor
        fields = ("id", "user", "courses")

    def validate_user(self, user):
        if self.instance and self.instance.user_id != user.pk:
            raise serializers.ValidationError("An instructor profile cannot be reassigned.")
        return user


class VehicleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vehicle
        fields = ("id", "registration", "label", "is_active")


class WindowSerializer(serializers.ModelSerializer):
    class Meta:
        model = InstructorWindow
        fields = ("id", "instructor", "kind", "starts_at", "ends_at")

    def validate(self, attrs):
        if attrs["ends_at"] <= attrs["starts_at"]:
            raise serializers.ValidationError({"ends_at": "Must be after the start time."})
        return attrs


class SlotSerializer(serializers.Serializer):
    instructor = serializers.PrimaryKeyRelatedField(queryset=Instructor.objects.all())
    vehicle = serializers.PrimaryKeyRelatedField(queryset=Vehicle.objects.all())
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()

    def validate(self, attrs):
        if attrs["ends_at"] <= attrs["starts_at"]:
            raise serializers.ValidationError({"ends_at": "Must be after the start time."})
        return attrs


class ReservationSerializer(SlotSerializer):
    enrollment = serializers.PrimaryKeyRelatedField(queryset=Enrollment.objects.all())


class BookingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Booking
        fields = (
            "id", "enrollment", "learner", "instructor", "vehicle", "starts_at", "ends_at",
            "cancelled_at", "created_at",
        )
        read_only_fields = fields


class AvailabilitySerializer(serializers.Serializer):
    available = serializers.BooleanField()
    reason = serializers.CharField(allow_null=True)


class BookingEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = BookingEvent
        fields = ("id", "kind", "actor", "instructor", "vehicle", "starts_at", "ends_at", "created_at")
        read_only_fields = fields


class EntitlementGrantSerializer(serializers.Serializer):
    request_id = serializers.UUIDField()
    lessons = serializers.IntegerField(min_value=1, max_value=2_147_483_647)
    reason = serializers.CharField(max_length=250)


class EntitlementEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = EntitlementEntry
        fields = ("id", "booking", "actor", "kind", "lessons", "reason", "created_at")
        read_only_fields = fields


class EntitlementBalanceSerializer(serializers.Serializer):
    remaining_lessons = serializers.IntegerField()


class AttendanceCodeSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=512)


class IssuedAttendanceCodeSerializer(AttendanceCodeSerializer):
    expires_in_seconds = serializers.IntegerField()


class AttendanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attendance
        fields = ("id", "booking", "checked_in_at")
        read_only_fields = fields


class AssessmentInputSerializer(serializers.Serializer):
    score = serializers.IntegerField(min_value=0, max_value=100)
    notes = serializers.CharField(max_length=4000, allow_blank=True, default="")


class AssessmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Assessment
        fields = ("booking", "recorded_by", "score", "notes", "created_at")
        read_only_fields = fields
