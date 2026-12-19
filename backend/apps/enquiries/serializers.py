from rest_framework import serializers

from .models import Enquiry, EnquiryConversion, EnquiryStatusChange


class EnquirySerializer(serializers.ModelSerializer):
    class Meta:
        model = Enquiry
        fields = ("id", "name", "phone", "email", "notes", "status", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_status(self, value):
        if self.instance and self.instance.status == Enquiry.Status.CONVERTED:
            if value != Enquiry.Status.CONVERTED:
                raise serializers.ValidationError("A converted enquiry cannot change status.")
        elif value == Enquiry.Status.CONVERTED:
            raise serializers.ValidationError("Use the conversion endpoint to link a learner.")
        return value

    def validate(self, attrs):
        phone = attrs.get("phone", getattr(self.instance, "phone", ""))
        email = attrs.get("email", getattr(self.instance, "email", ""))
        if not phone and not email:
            raise serializers.ValidationError("Provide a phone number or email address.")
        return attrs


class EnquiryStatusChangeSerializer(serializers.ModelSerializer):
    class Meta:
        model = EnquiryStatusChange
        fields = ("id", "previous_status", "new_status", "changed_by", "created_at")
        read_only_fields = fields


class EnquiryConversionSerializer(serializers.ModelSerializer):
    class Meta:
        model = EnquiryConversion
        fields = ("enquiry", "learner", "converted_by", "created_at")
        read_only_fields = ("enquiry", "converted_by", "created_at")
