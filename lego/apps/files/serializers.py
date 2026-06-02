from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError

from lego.apps.files.models import File, FileReference

from .validators import KEY_REGEX


class FileUploadSerializer(serializers.Serializer):
    key = serializers.RegexField(regex=KEY_REGEX)
    public = serializers.BooleanField(required=True)


class FileSaveForUseSerializer(serializers.ModelSerializer):
    class Meta:
        model = File
        save_for_use = serializers.BooleanField(required=True)

        fields = (
            "token",
            "save_for_use",
        )

    def validate(self, data):
        if self.instance.token != data["token"]:
            raise PermissionDenied()
        if "save_for_use" not in data:
            raise ValidationError()
        return data


class FileReferenceSerializer(serializers.ModelSerializer):
    content_type = serializers.CharField(source="content_type.model")
    object_id = serializers.IntegerField()
    usage_context = serializers.CharField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()
    object_title = serializers.SerializerMethodField()
    object_exists = serializers.SerializerMethodField()

    class Meta:
        model = FileReference
        fields = (
            "content_type",
            "object_id",
            "usage_context",
            "created_at",
            "updated_at",
            "object_title",
            "object_exists",
        )

    def get_object_title(self, obj):
        try:
            content_object = obj.content_object
            if content_object is None:
                return None
            title_fields = ["title", "name", "username", "full_name", "display_name"]
            for field in title_fields:
                value = getattr(content_object, field, None)
                if value:
                    return str(value)
            return f"{obj.content_type.model} #{obj.object_id}"
        except Exception:
            return None

    def get_object_exists(self, obj):
        try:
            return obj.content_object is not None
        except Exception:
            return False
