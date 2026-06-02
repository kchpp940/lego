from lego.apps.action_handlers.handler import Handler
from lego.apps.action_handlers.registry import register_handler
from lego.apps.feeds.activity import Activity
from lego.apps.feeds.feed_manager import feed_manager
from lego.apps.feeds.models import NotificationFeed, PersonalFeed
from lego.apps.feeds.verbs import AnnouncementVerb
from lego.apps.notifications.models import Announcement
from lego.apps.notifications.notifications import AnnouncementNotification


class AnnouncementHandler(Handler):
    model = Announcement
    manager = feed_manager

    def handle_send(self, announcement):
        if not announcement.created_by:
            return

        activity = Activity(
            actor=announcement.created_by,
            verb=AnnouncementVerb,
            object=announcement,
            time=announcement.created_at,
            extra_context={},
        )
        recipients = announcement.lookup_recipients()
        recipient_ids = [recipient.pk for recipient in recipients]

        # NOTE: Feed filtering and websocket notifications are now handled by feed_manager:
        # - Websocket is sent independently to all users with WEBSOCKET enabled
        # - Feed is only added for users with FEED enabled
        self.manager.add_activity(
            activity,
            recipient_ids,
            [NotificationFeed, PersonalFeed],
        )

        # Send notifications (email/push), Notification.notify() already checks settings
        for recipient in recipients:
            notification = AnnouncementNotification(
                recipient, announcement=announcement
            )
            notification.notify()


register_handler(AnnouncementHandler)
