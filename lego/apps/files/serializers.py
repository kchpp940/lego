from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError

from lego.apps.files.constants import READY
from lego.apps.files.models import File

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

    def __init__(self, *args, allowed_types=None, **kwargs):
        super().__init__(*args, **kwargs)
        if allowed_types is None:
            raise TypeError("FileSaveForUseSerializer requires allowed_types argument")
        self.allowed_types = allowed_types

    def validate(self, data):
        if self.instance.token != data["token"]:
            raise PermissionDenied()
        if self.instance.state != READY:
            raise ValidationError("File is not in a ready state.")
        if self.instance.file_type not in self.allowed_types:
            raise ValidationError("File type not allowed for this use case.")
        if "save_for_use" not in data:
            raise ValidationError()
        return data
