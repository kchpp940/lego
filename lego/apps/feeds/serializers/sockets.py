from rest_framework import serializers

from lego.apps.feeds.serializers.feeds import AggregatedFeedSerializer
from lego.apps.websockets.serializers import WebsocketSerializer


class RealtimeEventPayloadSerializer(serializers.Serializer):
    activity_id = serializers.CharField()
    verb = serializers.CharField()
    verb_id = serializers.IntegerField()
    time = serializers.DateTimeField()
    actor = serializers.CharField(required=False, allow_null=True)
    object = serializers.CharField()
    target = serializers.CharField(required=False, allow_null=True)
    extra_context = serializers.DictField(default={})
    context = serializers.DictField(default={})


class RealtimeEventSocketSerializer(WebsocketSerializer):
    type = serializers.CharField()
    payload = RealtimeEventPayloadSerializer()


class FeedActivitySocketSerializer(WebsocketSerializer):
    payload = AggregatedFeedSerializer()
    meta = {}
