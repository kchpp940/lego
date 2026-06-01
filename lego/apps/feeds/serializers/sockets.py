from rest_framework import serializers

from lego.apps.feeds.serializers.feeds import AggregatedFeedSerializer
from lego.apps.websockets.serializers import WebsocketSerializer


class FeedActivitySocketSerializer(WebsocketSerializer):
    payload = AggregatedFeedSerializer()
    meta = {}


class NotificationCountsSocketSerializer(WebsocketSerializer):
    unseen_count = serializers.IntegerField()
    unread_count = serializers.IntegerField()

    def to_representation(self, instance):
        return {
            "type": "SOCKET_NOTIFICATION_COUNTS",
            "meta": {},
            "payload": {
                "unseen_count": instance["unseen_count"],
                "unread_count": instance["unread_count"],
            },
        }
