from rest_framework import serializers

from lego.apps.files.fields import ImageField
from lego.apps.files.models import sync_file_reference
from lego.apps.users import constants
from lego.apps.users.models import AbakusGroup, Membership


class DetailedAbakusGroupSerializer(serializers.ModelSerializer):
    logo = ImageField(
        required=False, allow_null=True, options={"height": 400, "width": 400}
    )

    class Meta:
        model = AbakusGroup
        fields = (
            "id",
            "name",
            "description",
            "contact_email",
            "parent",
            "permissions",
            "parent_permissions",
            "type",
            "text",
            "logo",
            "number_of_users",
            "show_badge",
            "active",
        )

    def create(self, validated_data):
        if validated_data.get("type", None) == "interesse":
            validated_data["parent"] = AbakusGroup.objects.get(name="Interessegrupper")
        group = super(DetailedAbakusGroupSerializer, self).create(validated_data)
        user = self.context["request"].user
        Membership.objects.create(
            **{"user": user, "abakus_group": group, "role": constants.LEADER}
        )
        new_logo = validated_data.get("logo")
        if new_logo:
            sync_file_reference(
                group, "logo", "group_logo",
                old_file=None, new_file=new_logo,
            )
        return group

    def update(self, instance, validated_data):
        old_logo = instance.logo
        result = super().update(instance, validated_data)
        new_logo = validated_data.get("logo", old_logo)
        sync_file_reference(
            instance, "logo", "group_logo",
            old_file=old_logo, new_file=new_logo,
        )
        return result


class PublicAbakusGroupSerializer(serializers.ModelSerializer):
    logo = ImageField(required=False, options={"height": 400, "width": 400})
    logo_placeholder = ImageField(
        source="logo",
        required=False,
        options={"height": 40, "width": 40, "filters": ["blur(20)"]},
    )

    class Meta:
        model = AbakusGroup
        fields = (
            "id",
            "name",
            "description",
            "contact_email",
            "parent",
            "logo",
            "logo_placeholder",
            "type",
            "show_badge",
            "active",
        )


class AbakusGroupNameSerializer(serializers.ModelSerializer):
    class Meta:
        model = AbakusGroup
        fields = ("name", "id")


class PublicListAbakusGroupSerializer(PublicAbakusGroupSerializer):
    logo = ImageField(required=False, options={"height": 400, "width": 400})

    class Meta:
        model = AbakusGroup
        fields = PublicAbakusGroupSerializer.Meta.fields + ("number_of_users",)


class PublicDetailedAbakusGroupSerializer(PublicListAbakusGroupSerializer):
    logo = ImageField(required=False, options={"height": 400, "width": 400})

    class Meta:
        model = AbakusGroup
        fields = PublicListAbakusGroupSerializer.Meta.fields + ("text",)
