from rest_framework import serializers
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.crypto import constant_time_compare
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import get_md5_hash_password

from .models import AccountAuditEvent, User

PROVISIONABLE_ROLE_CHOICES = [role for role in User.Role.choices if role[0] != User.Role.ADMIN]


class PasswordAwareTokenRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        token = self.token_class(attrs["refresh"])
        user = User.objects.filter(pk=token.get(api_settings.USER_ID_CLAIM)).first()
        if not user or not constant_time_compare(
            token.get(api_settings.REVOKE_TOKEN_CLAIM, ""), get_md5_hash_password(user.password)
        ):
            raise AuthenticationFailed("Token is no longer valid.", code="token_invalid")
        return super().validate(attrs)


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False, style={"input_type": "password"})
    new_password = serializers.CharField(write_only=True, trim_whitespace=False, style={"input_type": "password"})

    def validate(self, attrs):
        user = self.context["user"]
        if not user.check_password(attrs["current_password"]):
            raise serializers.ValidationError({"current_password": "Current password is incorrect."})
        try:
            password_validation.validate_password(attrs["new_password"], user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"new_password": list(exc.messages)})
        return attrs

    def save(self, **kwargs):
        user = self.context["user"]
        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password"])
        AccountAuditEvent.objects.create(user=user, actor=user, action="password_changed")


class CurrentUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email", "phone", "first_name", "last_name", "role")
        read_only_fields = fields


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(write_only=True)

    def validate_refresh(self, value):
        try:
            token = RefreshToken(value)
            if str(token.get("user_id")) != str(self.context["request"].user.pk):
                raise serializers.ValidationError("Invalid refresh token.")
        except TokenError:
            raise serializers.ValidationError("Invalid or expired refresh token.")
        return token

    def save(self, **kwargs):
        self.validated_data["refresh"].blacklist()


class AccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (*CurrentUserSerializer.Meta.fields, "is_active")
        read_only_fields = fields


class AccountCreateSerializer(serializers.ModelSerializer):
    role = serializers.ChoiceField(choices=PROVISIONABLE_ROLE_CHOICES)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=256, style={"input_type": "password"})

    class Meta:
        model = User
        fields = (*CurrentUserSerializer.Meta.fields, "password")
        read_only_fields = ("id",)

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account already uses this email address.")
        return value

    def validate_phone(self, value):
        return value or None

    def validate(self, attrs):
        password = attrs["password"]
        candidate = User(**{key: value for key, value in attrs.items() if key != "password"})
        try:
            password_validation.validate_password(password, candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class AccountPasswordSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=256, style={"input_type": "password"})

    def validate_password(self, value):
        try:
            password_validation.validate_password(value, self.context["user"])
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        return value
