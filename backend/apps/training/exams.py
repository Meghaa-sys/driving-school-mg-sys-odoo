from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response

from apps.accounts.models import User
from apps.enquiries.views import EnquiryPagination
from common.permissions.roles import HasAllowedRole

from .models import ExamAttempt, Learner, PracticeExam

EXAM_STAFF = (User.Role.ADMIN, User.Role.OFFICE)


class ExamConflict(APIException):
    status_code = 409


class PublicQuestionSerializer(serializers.Serializer):
    prompt = serializers.CharField(max_length=1000)
    choices = serializers.ListField(child=serializers.CharField(max_length=400), min_length=2, max_length=8)


class AuthoredQuestionSerializer(PublicQuestionSerializer):
    answer_index = serializers.IntegerField(min_value=0, write_only=True)

    def validate(self, attrs):
        choices = attrs["choices"]
        if attrs["answer_index"] >= len(choices):
            raise serializers.ValidationError({"answer_index": "Choose an index present in the choices."})
        if len(set(choices)) != len(choices):
            raise serializers.ValidationError({"choices": "Choices must be distinct."})
        return attrs


class ExamSerializer(serializers.ModelSerializer):
    questions = PublicQuestionSerializer(many=True, read_only=True)

    class Meta:
        model = PracticeExam
        fields = ("id", "title", "questions", "pass_percentage", "retired_at")
        read_only_fields = fields


class ExamCreateSerializer(serializers.ModelSerializer):
    questions = AuthoredQuestionSerializer(many=True, allow_empty=False, max_length=100)
    pass_percentage = serializers.IntegerField(min_value=1, max_value=100)

    class Meta:
        model = PracticeExam
        fields = ("title", "questions", "pass_percentage")


class SubmissionSerializer(serializers.Serializer):
    answers = serializers.ListField(child=serializers.IntegerField(min_value=0, max_value=7), min_length=1, max_length=100)


class ExamAttemptSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExamAttempt
        fields = ("exam", "correct_count", "question_count", "passed", "submitted_at")
        read_only_fields = fields


class PracticeExamViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasAllowedRole]
    allowed_roles = (*EXAM_STAFF, User.Role.LEARNER)
    queryset = PracticeExam.objects.all()
    serializer_class = ExamSerializer
    pagination_class = EnquiryPagination

    def get_permissions(self):
        if self.action == "create":
            self.allowed_roles = EXAM_STAFF
        return super().get_permissions()

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if not user.is_authenticated:
            return queryset.none()
        if user.role in EXAM_STAFF:
            return queryset
        if user.role == User.Role.LEARNER:
            completed = ExamAttempt.objects.filter(learner__user=user).values("exam_id")
            return queryset.filter(Q(retired_at__isnull=True) | Q(pk__in=completed))
        return queryset.none()

    @extend_schema(request=ExamCreateSerializer, responses={201: ExamSerializer})
    def create(self, request):
        serializer = ExamCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        exam = serializer.save(created_by=request.user)
        return Response(self.get_serializer(exam).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=None, responses=ExamSerializer)
    @action(detail=True, methods=["post"], allowed_roles=EXAM_STAFF)
    @transaction.atomic
    def retire(self, request, pk=None):
        self.queryset = self.get_queryset().select_for_update()
        exam = self.get_object()
        if exam.retired_at is None:
            exam.retired_at = timezone.now()
            exam.save(update_fields=["retired_at"])
        return Response(self.get_serializer(exam).data)

    @extend_schema(request=SubmissionSerializer, responses={200: ExamAttemptSerializer, 201: ExamAttemptSerializer})
    @action(detail=True, methods=["post"], allowed_roles=(User.Role.LEARNER,))
    @transaction.atomic
    def submit(self, request, pk=None):
        self.queryset = self.get_queryset().select_for_update()
        exam = self.get_object()
        learner = get_object_or_404(Learner, user=request.user)
        serializer = SubmissionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        answers = serializer.validated_data["answers"]
        previous = ExamAttempt.objects.filter(exam=exam, learner=learner).first()
        if previous:
            if previous.answers != answers:
                raise ExamConflict("An attempt has already been graded for this exam.")
            return Response(ExamAttemptSerializer(previous).data)
        if exam.retired_at is not None:
            raise ExamConflict("This exam has been retired.")
        if len(answers) != len(exam.questions):
            raise serializers.ValidationError({"answers": "Provide one choice per question."})
        correct = 0
        for index, (answer, question) in enumerate(zip(answers, exam.questions), start=1):
            if answer >= len(question["choices"]):
                raise serializers.ValidationError({"answers": f"Question {index} has no choice at that index."})
            correct += answer == question["answer_index"]
        count = len(exam.questions)
        attempt = ExamAttempt.objects.create(
            exam=exam, learner=learner, answers=answers, correct_count=correct, question_count=count,
            passed=correct * 100 >= exam.pass_percentage * count,
        )
        return Response(ExamAttemptSerializer(attempt).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses=ExamAttemptSerializer)
    @action(detail=True, allowed_roles=(User.Role.LEARNER,))
    def result(self, request, pk=None):
        attempt = get_object_or_404(ExamAttempt, exam=self.get_object(), learner__user=request.user)
        return Response(ExamAttemptSerializer(attempt).data)
