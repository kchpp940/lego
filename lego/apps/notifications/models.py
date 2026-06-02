from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.utils import timezone

from lego.apps.action_handlers.events import handle_event
from lego.apps.meetings import constants
from lego.utils.models import BasisModel

from .constants import (
    ACTIVITY,
    CHANNEL_CHOICES,
    CHANNELS,
    FEED,
    NOTIFICATION_CHOICES,
    NOTIFICATION_TYPES,
    NOTIFICATION_TYPE_TO_CATEGORY,
    VERB_TO_NOTIFICATION_CATEGORY,
    WEBSOCKET,
)


def _default_channels():
    return CHANNELS


class NotificationSetting(models.Model):
    """
    All notifications are enabled by default. We need to create an instance of this model
    to adjust this.
    """

    user = models.ForeignKey("users.User", on_delete=models.CASCADE)
    notification_type = models.CharField(max_length=64, choices=NOTIFICATION_CHOICES)
    enabled = models.BooleanField(default=True)
    channels = ArrayField(
        models.CharField(max_length=64, choices=CHANNEL_CHOICES),
        default=_default_channels,
        null=True,
        blank=True,
    )

    class Meta:
        unique_together = (("user", "notification_type"),)

    @classmethod
    def active_channels(cls, user, notification_type):
        """
        Return a list of active notification channels for a given notification type.
        Also checks the user-facing category settings.
        """
        if notification_type not in NOTIFICATION_TYPES:
            raise ValueError("You asked for an invalid notification_type")

        category = cls.get_category_for_notification_type(notification_type)

        try:
            type_setting = cls.objects.get(user=user, notification_type=notification_type)
        except cls.DoesNotExist:
            type_setting = None

        try:
            category_setting = cls.objects.get(user=user, notification_type=category)
        except cls.DoesNotExist:
            category_setting = None

        if type_setting and not type_setting.enabled:
            return []
        if category_setting and not category_setting.enabled:
            return []

        type_channels = type_setting.channels if type_setting else CHANNELS
        category_channels = category_setting.channels if category_setting else CHANNELS

        return list(set(type_channels) & set(category_channels) & set(CHANNELS))

    @classmethod
    def lookup_setting(cls, user, notification_type):
        return cls.objects.get_or_create(
            user=user,
            notification_type=notification_type,
            defaults={"enabled": True, "channels": CHANNELS},
        )

    @classmethod
    def get_category_for_notification_type(cls, notification_type):
        """
        Get the user-facing category for a given notification type.
        Falls back to ACTIVITY if no mapping exists.
        """
        return NOTIFICATION_TYPE_TO_CATEGORY.get(notification_type, ACTIVITY)

    @classmethod
    def get_category_for_verb(cls, verb_id):
        """
        Get the notification category for a given feed verb ID.
        Falls back to ACTIVITY if no mapping exists.
        """
        return VERB_TO_NOTIFICATION_CATEGORY.get(verb_id, ACTIVITY)

    @classmethod
    def is_channel_enabled(cls, user, notification_type, channel):
        """
        Check if a specific channel is enabled for a user and notification type.
        Also checks the user-facing category settings.
        """
        if notification_type not in NOTIFICATION_TYPES:
            raise ValueError("You asked for an invalid notification_type")

        category = cls.get_category_for_notification_type(notification_type)

        try:
            type_setting = cls.objects.get(user=user, notification_type=notification_type)
        except cls.DoesNotExist:
            type_setting = None

        try:
            category_setting = cls.objects.get(user=user, notification_type=category)
        except cls.DoesNotExist:
            category_setting = None

        if type_setting and not type_setting.enabled:
            return False
        if category_setting and not category_setting.enabled:
            return False

        type_channels = type_setting.channels if type_setting else CHANNELS
        category_channels = category_setting.channels if category_setting else CHANNELS

        return channel in type_channels and channel in category_channels

    @classmethod
    def is_feed_enabled(cls, user, notification_type):
        """Check if feed (in-app) notifications are enabled."""
        return cls.is_channel_enabled(user, notification_type, FEED)

    @classmethod
    def is_websocket_enabled(cls, user, notification_type):
        """Check if websocket (real-time) notifications are enabled."""
        return cls.is_channel_enabled(user, notification_type, WEBSOCKET)

    @classmethod
    def is_feed_enabled_for_verb(cls, user, verb_id):
        """Check if feed notifications are enabled for a given verb."""
        category = cls.get_category_for_verb(verb_id)
        return cls.is_channel_enabled(user, category, FEED)

    @classmethod
    def is_websocket_enabled_for_verb(cls, user, verb_id):
        """Check if websocket notifications are enabled for a given verb."""
        category = cls.get_category_for_verb(verb_id)
        return cls.is_channel_enabled(user, category, WEBSOCKET)

    @classmethod
    def filter_recipients_by_channel(cls, recipients, notification_type, channel):
        """
        Filter a list of user IDs, returning only those who have the specified channel enabled
        for the given notification type.
        """
        category = cls.get_category_for_notification_type(notification_type)

        disabled = set(
            cls.objects.filter(
                user__id__in=recipients,
                notification_type__in=[notification_type, category],
                enabled=False,
            ).values_list("user__id", flat=True)
        )

        channel_disabled = set(
            cls.objects.filter(
                user__id__in=recipients,
                notification_type__in=[notification_type, category],
                enabled=True,
            ).exclude(channels__contains=[channel]).values_list("user__id", flat=True)
        )

        enabled_recipients = [
            r for r in recipients if r not in disabled and r not in channel_disabled
        ]

        return enabled_recipients

    @classmethod
    def filter_recipients_by_verb(cls, recipients, verb_id, channel):
        """
        Filter a list of user IDs based on verb ID and channel.
        """
        category = cls.get_category_for_verb(verb_id)

        disabled = set(
            cls.objects.filter(
                user__id__in=recipients,
                notification_type=category,
                enabled=False,
            ).values_list("user__id", flat=True)
        )

        channel_disabled = set(
            cls.objects.filter(
                user__id__in=recipients,
                notification_type=category,
                enabled=True,
            ).exclude(channels__contains=[channel]).values_list("user__id", flat=True)
        )

        enabled_recipients = [
            r for r in recipients if r not in disabled and r not in channel_disabled
        ]

        return enabled_recipients


class Announcement(BasisModel):
    """
    Send important messages to selected recipients.
    A notification is created when a message is saved.
    This works in the same way as restricted mail.
    The lookup functions on the relations is called announcement_lookup.
    """

    message = models.TextField()
    sent = models.DateTimeField(null=True, default=None)

    MANY_TO_MANY_RELATIONS = ["users", "groups"]

    users = models.ManyToManyField("users.User", blank=True)
    groups = models.ManyToManyField("users.AbakusGroup", blank=True)
    events = models.ManyToManyField("events.Event", blank=True)
    exclude_waiting_list = models.BooleanField(default=False)
    meetings = models.ManyToManyField("meetings.Meeting", blank=True)
    meeting_invitation_status = models.CharField(
        max_length=50, choices=constants.INVITATION_STATUS_TYPES, blank=True
    )
    from_group = models.ForeignKey(
        "users.AbakusGroup",
        on_delete=models.PROTECT,
        related_name="from_group",
        null=True,
        blank=True,
    )

    def lookup_recipients(self):
        """
        Lookup users that should receive this message.
        """
        all_users = []

        for relation_name in self.MANY_TO_MANY_RELATIONS:
            relation = getattr(self, relation_name)
            for instance in relation.all():
                announcement_lookup = getattr(instance, "announcement_lookup", None)
                if announcement_lookup:
                    users = announcement_lookup()
                    all_users += list(users)

        for event in self.events.all():
            all_users += event.announcement_lookup(self.exclude_waiting_list)

        for meeting in self.meetings.all():
            all_users += meeting.announcement_lookup(self.meeting_invitation_status)

        return list(set(all_users))

    def send(self):
        if self.sent:
            # Message is sent already, nothing to do!
            return

        handle_event(self, "send")
        self.sent = timezone.now()
        self.save()
