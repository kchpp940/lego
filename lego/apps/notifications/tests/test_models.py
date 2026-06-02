from lego.apps.notifications import constants
from lego.apps.notifications.models import NotificationSetting
from lego.apps.users.models import User
from lego.utils.test_utils import BaseTestCase


class NotificationSettingTestCase(BaseTestCase):
    fixtures = [
        "test_abakus_groups.yaml",
        "test_users.yaml",
        "test_notification_settings.yaml",
    ]

    def test_no_restrictions(self):
        """
        A user with no setting should get a list of all channels when asking for a valid
        notification_type
        """
        user = User.objects.get(pk=1)
        self.assertEqual(
            NotificationSetting.active_channels(user, constants.WEEKLY_MAIL),
            constants.CHANNELS,
        )

    def test_invalid_notification_type(self):
        """Invalid notification type should raise a ValueError"""
        user = User.objects.get(pk=1)
        self.assertRaises(
            ValueError, NotificationSetting.active_channels, user, "invalid"
        )

    def test_disabled(self):
        """enabled=False should return an empty list"""
        user2 = User.objects.get(pk=2)
        user3 = User.objects.get(pk=3)

        self.assertEqual(
            NotificationSetting.active_channels(user2, constants.WEEKLY_MAIL), []
        )
        self.assertEqual(
            NotificationSetting.active_channels(user3, constants.WEEKLY_MAIL), []
        )

    def test_enabled(self):
        """enabled=True should return a list with valid channels"""
        user = User.objects.get(pk=4)

        self.assertEqual(
            NotificationSetting.active_channels(user, constants.WEEKLY_MAIL),
            [constants.EMAIL],
        )

    def test_category_disabled_disables_type(self):
        """Disabling a category should disable all notification types in that category"""
        user = User.objects.get(pk=1)
        NotificationSetting.objects.create(
            user=user, notification_type=constants.ACTIVITY, enabled=False
        )
        self.assertEqual(
            NotificationSetting.active_channels(user, constants.EVENT_BUMP), []
        )
        self.assertEqual(
            NotificationSetting.active_channels(user, constants.MEETING_INVITE), []
        )

    def test_category_channel_filter(self):
        """Category channel settings should intersect with type channel settings"""
        user = User.objects.get(pk=1)
        NotificationSetting.objects.create(
            user=user,
            notification_type=constants.ARTICLE_COMMENT,
            enabled=True,
            channels=[constants.EMAIL, constants.FEED],
        )
        NotificationSetting.objects.create(
            user=user,
            notification_type=constants.COMMENT_REPLY,
            enabled=True,
            channels=[constants.EMAIL, constants.PUSH],
        )
        self.assertEqual(
            sorted(NotificationSetting.active_channels(user, constants.COMMENT_REPLY)),
            sorted([constants.EMAIL]),
        )

    def test_feed_channel(self):
        """Feed channel should be independently controllable"""
        user = User.objects.get(pk=1)
        NotificationSetting.objects.create(
            user=user,
            notification_type=constants.EVENT_BUMP,
            enabled=True,
            channels=[constants.EMAIL, constants.FEED],
        )
        self.assertTrue(
            NotificationSetting.is_channel_enabled(
                user, constants.EVENT_BUMP, constants.EMAIL
            )
        )
        self.assertTrue(
            NotificationSetting.is_channel_enabled(
                user, constants.EVENT_BUMP, constants.FEED
            )
        )
        self.assertFalse(
            NotificationSetting.is_channel_enabled(
                user, constants.EVENT_BUMP, constants.PUSH
            )
        )
        self.assertFalse(
            NotificationSetting.is_channel_enabled(
                user, constants.EVENT_BUMP, constants.WEBSOCKET
            )
        )

    def test_websocket_channel(self):
        """Websocket channel should be independently controllable"""
        user = User.objects.get(pk=1)
        NotificationSetting.objects.create(
            user=user,
            notification_type=constants.SYSTEM_ANNOUNCEMENT,
            enabled=True,
            channels=[constants.FEED, constants.WEBSOCKET],
        )
        self.assertTrue(
            NotificationSetting.is_channel_enabled(
                user, constants.ANNOUNCEMENT, constants.WEBSOCKET
            )
        )
        self.assertFalse(
            NotificationSetting.is_channel_enabled(
                user, constants.ANNOUNCEMENT, constants.EMAIL
            )
        )

    def test_filter_recipients_by_channel(self):
        """filter_recipients_by_channel should exclude users with disabled channels"""
        user1 = User.objects.get(pk=1)
        user2 = User.objects.get(pk=2)
        user3 = User.objects.get(pk=3)

        NotificationSetting.objects.create(
            user=user1,
            notification_type=constants.ANNOUNCEMENT,
            enabled=True,
            channels=[constants.EMAIL],
        )
        NotificationSetting.objects.create(
            user=user2,
            notification_type=constants.ANNOUNCEMENT,
            enabled=True,
            channels=[constants.EMAIL, constants.FEED],
        )
        NotificationSetting.objects.create(
            user=user3,
            notification_type=constants.SYSTEM_ANNOUNCEMENT,
            enabled=False,
        )

        recipients = [user1.pk, user2.pk, user3.pk]
        feed_recipients = NotificationSetting.filter_recipients_by_channel(
            recipients, constants.ANNOUNCEMENT, constants.FEED
        )
        self.assertEqual(feed_recipients, [user2.pk])

    def test_get_category_for_notification_type(self):
        """get_category_for_notification_type should return correct category"""
        self.assertEqual(
            NotificationSetting.get_category_for_notification_type(constants.EVENT_BUMP),
            constants.ACTIVITY,
        )
        self.assertEqual(
            NotificationSetting.get_category_for_notification_type(constants.COMMENT_REPLY),
            constants.ARTICLE_COMMENT,
        )
        self.assertEqual(
            NotificationSetting.get_category_for_notification_type(constants.ANNOUNCEMENT),
            constants.SYSTEM_ANNOUNCEMENT,
        )
        self.assertEqual(
            NotificationSetting.get_category_for_notification_type(constants.REGISTRATION_REMINDER),
            constants.FOLLOW_REMINDER,
        )

    def test_no_category_setting_falls_back_to_all_channels(self):
        """When no category setting exists, all channels should be available"""
        user = User.objects.get(pk=1)
        NotificationSetting.objects.create(
            user=user,
            notification_type=constants.EVENT_BUMP,
            enabled=True,
            channels=[constants.EMAIL, constants.FEED],
        )
        result = NotificationSetting.active_channels(user, constants.EVENT_BUMP)
        self.assertEqual(sorted(result), sorted([constants.EMAIL, constants.FEED]))
