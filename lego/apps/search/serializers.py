from rest_framework import serializers

from .registry import index_registry


def get_valid_content_types():
    return list(index_registry.keys())


def validate_content_types(types):
    if not types:
        return []

    valid_types = get_valid_content_types()
    invalid_types = [t for t in types if t not in valid_types]
    if invalid_types:
        raise serializers.ValidationError(
            f"Invalid content types: {', '.join(invalid_types)}. "
            f"Valid types are: {', '.join(valid_types)}"
        )
    return types


class QuerySerializer(serializers.Serializer):
    query = serializers.CharField()
    types = serializers.ListField(child=serializers.CharField(), default=[])
    filters = serializers.DictField(
        child=serializers.ListField(child=serializers.CharField()), default={}
    )

    def validate_types(self, value):
        return validate_content_types(value)


class AutocompleteSerializer(serializers.Serializer):
    query = serializers.CharField()
    types = serializers.ListField(child=serializers.CharField(), default=[])

    def validate_types(self, value):
        return validate_content_types(value)
