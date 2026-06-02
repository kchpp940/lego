from lego.apps.feeds.constants import ADD, REMOVE
from lego.apps.feeds.models import NotificationFeed
from lego.apps.feeds.websockets import notify_websocket_direct
from lego.apps.notifications.models import NotificationSetting
from lego.apps.notifications.constants import FEED, WEBSOCKET

from .tasks import feed_fanout
from .utils import chunks


class FeedManager:
    fanout_chunk_size = 10

    def add_activity(self, activity, recipients, feed_classes):
        for feed in feed_classes:
            if feed == NotificationFeed:
                self._notify_websocket_independent(activity, set(recipients))
            self._feed_operation(ADD, activity, set(recipients), feed)

    def _notify_websocket_independent(self, activity, recipients):
        """
        Send lightweight SOCKET_REALTIME_EVENT to users who:
        - Have WEBSOCKET enabled
        - Have FEED disabled (they won't get SOCKET_NEW_NOTIFICATION)
        Users with both channels enabled get SOCKET_NEW_NOTIFICATION from add_to_feed.
        """
        verb_id = activity.verb.id

        websocket_enabled = NotificationSetting.filter_recipients_by_verb(
            list(recipients), verb_id, WEBSOCKET
        )
        feed_enabled = NotificationSetting.filter_recipients_by_verb(
            list(recipients), verb_id, FEED
        )

        feed_enabled_set = set(feed_enabled)
        websocket_only = [r for r in websocket_enabled if r not in feed_enabled_set]

        for user_id in websocket_only:
            notify_websocket_direct(activity, user_id)

    def remove_activity(self, activity, recipients, feed_classes):
        """
        The remove action ignores the recipient, the recipients argument is unused.
        """
        for feed in feed_classes:
            self._feed_operation(REMOVE, activity, set(), feed)

    def retrieve_feed(self, feed_class, feed_id):
        return feed_class.objects.filter(feed_id=str(feed_id))

    def _filter_notification_recipients(self, activity, recipients, feed):
        """
        Filter recipients based on notification settings for NotificationFeed (FEED channel only).
        This does NOT affect websocket channel, which is handled by _notify_websocket_independent.
        """
        if feed == NotificationFeed and recipients:
            verb_id = activity.verb.id
            return NotificationSetting.filter_recipients_by_verb(
                list(recipients), verb_id, FEED
            )
        return list(recipients)

    def _feed_operation(self, operation, activity, recipients, feed):
        """
        Divide the fanout task into multiple celery tasks
        """
        if operation == ADD:
            recipients = self._filter_notification_recipients(activity, recipients, feed)

        if recipients:
            recipient_chunks = chunks(list(recipients), self.fanout_chunk_size)
            for chunk in recipient_chunks:
                feed_fanout.delay(
                    operation, activity.serialize(), chunk, feed._meta.model_name
                )
        else:
            feed_fanout.delay(
                operation, activity.serialize(), [], feed._meta.model_name
            )


feed_manager = FeedManager()
