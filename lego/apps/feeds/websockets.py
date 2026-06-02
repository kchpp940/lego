from __future__ import annotations

from typing import TYPE_CHECKING

from lego.apps.feeds.views import FeedViewSet
from lego.apps.feeds.serializers.sockets import (
    FeedActivitySocketSerializer,
    RealtimeEventSocketSerializer,
)
from lego.apps.notifications.models import NotificationSetting
from lego.apps.users.models import User
from lego.apps.websockets.groups import group_for_user
from lego.apps.websockets.notifiers import notify_group

if TYPE_CHECKING:
    from lego.apps.feeds.activity import Activity
    from lego.apps.feeds.models import NotificationFeed


def notify_websocket_direct(activity: Activity, user_id: int):
    """
    Send a realtime event notification via websocket.
    This is a "realtime reminder" event, NOT a full notification object.
    It does NOT contain a notification id — frontend should refresh from feed API
    to get the real aggregated notification id for mark operations.

    Message type: SOCKET_REALTIME_EVENT
    """
    verb_id = activity.verb.id
    try:
        user = User.objects.get(id=user_id)
        if not NotificationSetting.is_websocket_enabled_for_verb(user, verb_id):
            return
    except User.DoesNotExist:
        return

    group = group_for_user(user_id)

    activity_data = activity.serialize()

    payload = {
        "activity_id": activity.activity_id,
        "verb": activity.verb.infinitive,
        "verb_id": verb_id,
        "time": activity.time,
        "actor": activity_data.get("actor"),
        "object": activity_data.get("object"),
        "target": activity_data.get("target"),
        "extra_context": activity_data.get("extra_context", {}),
        "context": {},
    }

    payload_with_context = FeedViewSet.attach_metadata([payload])[0]

    serializer = RealtimeEventSocketSerializer(
        {
            "type": "SOCKET_REALTIME_EVENT",
            "meta": {},
            "payload": payload_with_context,
        }
    )
    notify_group(group, serializer.data)


def notify_new_notification(aggregated_activity: NotificationFeed):
    """
    Send a full notification feed item via websocket.
    Contains the real notification id for mark operations.
    This is called when writing to NotificationFeed (user has FEED enabled).

    Message type: SOCKET_NEW_NOTIFICATION
    """
    from lego.apps.feeds.views import FeedViewSet
    from lego.apps.users.models import User

    user_id = aggregated_activity.feed_id
    last_activity = aggregated_activity.last_activity

    if last_activity:
        verb_id = last_activity.verb.id
        try:
            user = User.objects.get(id=user_id)
            if not NotificationSetting.is_websocket_enabled_for_verb(user, verb_id):
                return
        except User.DoesNotExist:
            return

    group = group_for_user(user_id)
    serializer = FeedActivitySocketSerializer(
        {
            "type": "SOCKET_NEW_NOTIFICATION",
            "payload": aggregated_activity,
        }
    )
    data = serializer.data
    data["payload"] = FeedViewSet.attach_metadata([data["payload"]])[0]
    notify_group(group, data)
