from io import BytesIO

from django.http import FileResponse
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser

from apps.accounts.models import User
from apps.enquiries.views import EnquiryPagination
from common.permissions.roles import HasAllowedRole

from .models import Learner, LearnerDocument

MAX_DOCUMENT_SIZE = 5 * 1024 * 1024
DOCUMENT_STAFF = (User.Role.ADMIN, User.Role.OFFICE)


class DocumentSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True, max_length=255)

    class Meta:
        model = LearnerDocument
        fields = ("id", "learner", "label", "file", "filename", "size", "uploaded_by", "uploaded_at")
        read_only_fields = ("id", "filename", "size", "uploaded_by", "uploaded_at")

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        if request and getattr(request.user, "role", None) == User.Role.LEARNER:
            fields["learner"].queryset = Learner.objects.filter(user=request.user)
        return fields

    def validate_file(self, upload):
        if upload.size > MAX_DOCUMENT_SIZE:
            raise serializers.ValidationError("The file must be no larger than 5 MiB.")
        return upload

    def create(self, validated_data):
        upload = validated_data.pop("file")
        content = upload.read(MAX_DOCUMENT_SIZE + 1)
        if not content or len(content) > MAX_DOCUMENT_SIZE:
            raise serializers.ValidationError({"file": "The file must contain between 1 byte and 5 MiB."})
        return LearnerDocument.objects.create(
            **validated_data, filename=upload.name, size=len(content), content=content,
        )


class LearnerDocumentViewSet(
    mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet,
):
    permission_classes = [HasAllowedRole]
    allowed_roles = (*DOCUMENT_STAFF, User.Role.LEARNER)
    queryset = LearnerDocument.objects.defer("content")
    serializer_class = DocumentSerializer
    pagination_class = EnquiryPagination
    parser_classes = [MultiPartParser]

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if not user.is_authenticated:
            return queryset.none()
        if user.role in DOCUMENT_STAFF:
            return queryset
        return queryset.filter(learner__user=user) if user.role == User.Role.LEARNER else queryset.none()

    def perform_create(self, serializer):
        serializer.save(uploaded_by=self.request.user)

    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    @action(detail=True)
    def download(self, request, pk=None):
        document = self.get_object()
        response = FileResponse(
            BytesIO(document.content), as_attachment=True, filename=document.filename,
            content_type="application/octet-stream",
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
