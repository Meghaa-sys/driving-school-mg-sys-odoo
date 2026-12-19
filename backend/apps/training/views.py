from django.db import transaction
from rest_framework import mixins, serializers, viewsets

from apps.accounts.models import User
from apps.enquiries.views import EnquiryPagination
from apps.scheduling.models import EntitlementEntry
from common.permissions.roles import HasAllowedRole
from .models import Course, Enrollment, GuardianLink, GuardianLinkEvent, Learner
from .serializers import CourseSerializer, EnrollmentSerializer, GuardianLinkSerializer, LearnerSerializer


class StaffViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                   mixins.UpdateModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasAllowedRole]
    allowed_roles = (User.Role.ADMIN, User.Role.OFFICE)
    pagination_class = EnquiryPagination


class LearnerViewSet(StaffViewSet):
    queryset = Learner.objects.select_related("user")
    serializer_class = LearnerSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        user = User.objects.select_for_update().get(pk=serializer.validated_data["user"].pk)
        if user.role != User.Role.LEARNER:
            raise serializers.ValidationError({"user": "The user must have the learner role."})
        if Learner.objects.filter(user=user).exists():
            raise serializers.ValidationError({"user": "This user already has a learner profile."})
        serializer.save(user=user)


class CourseViewSet(StaffViewSet):
    queryset = Course.objects.all()
    serializer_class = CourseSerializer


class GuardianLinkViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                          mixins.DestroyModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasAllowedRole]
    allowed_roles = (User.Role.ADMIN, User.Role.OFFICE)
    pagination_class = EnquiryPagination
    queryset = GuardianLink.objects.select_related("guardian", "learner", "created_by")
    serializer_class = GuardianLinkSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        guardian = User.objects.select_for_update().get(pk=serializer.validated_data["guardian"].pk)
        if guardian.role != User.Role.PARENT or not guardian.is_active:
            raise serializers.ValidationError({"guardian": "Guardian must be an active parent account."})
        if GuardianLink.objects.filter(guardian=guardian, learner=serializer.validated_data["learner"]).exists():
            raise serializers.ValidationError({"guardian": "This guardian is already linked to the learner."})
        link = serializer.save(guardian=guardian, created_by=self.request.user)
        GuardianLinkEvent.objects.create(guardian=guardian, learner=link.learner, actor=self.request.user, action="granted")

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        self.queryset = self.get_queryset().select_for_update()
        return super().destroy(request, *args, **kwargs)

    def perform_destroy(self, instance):
        GuardianLinkEvent.objects.create(guardian=instance.guardian, learner=instance.learner,
                                         actor=self.request.user, action="revoked")
        instance.delete()


class MyLearnerViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasAllowedRole]
    allowed_roles = (User.Role.PARENT, User.Role.LEARNER)
    pagination_class = EnquiryPagination
    serializer_class = LearnerSerializer
    queryset = Learner.objects.none()

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return self.queryset
        if user.role == User.Role.PARENT:
            return Learner.objects.filter(guardian_links__guardian=user).select_related("user")
        return Learner.objects.filter(user=user).select_related("user")


class EnrollmentViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                        viewsets.GenericViewSet):
    permission_classes = [HasAllowedRole]
    allowed_roles = (User.Role.ADMIN, User.Role.OFFICE)
    pagination_class = EnquiryPagination
    queryset = Enrollment.objects.select_related("learner", "course", "created_by")
    serializer_class = EnrollmentSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        course = Course.objects.select_for_update().get(pk=serializer.validated_data["course"].pk)
        if not course.is_active:
            raise serializers.ValidationError({"course": "Inactive courses cannot accept enrollments."})
        enrollment = serializer.save(course=course, course_name=course.name, course_description=course.description,
                                     created_by=self.request.user)
        if course.included_lessons:
            EntitlementEntry.objects.create(
                enrollment=enrollment, actor=self.request.user,
                kind=EntitlementEntry.Kind.COURSE_GRANT, lessons=course.included_lessons,
            )
