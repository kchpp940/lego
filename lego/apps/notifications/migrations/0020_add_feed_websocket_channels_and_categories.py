from django.db import migrations
from django.contrib.postgres.fields import ArrayField
from django.db import models


def add_new_channels_to_existing(apps, schema_editor):
    NotificationSetting = apps.get_model("notifications", "NotificationSetting")
    for setting in NotificationSetting.objects.all():
        if setting.channels:
            updated = list(set(setting.channels) | {"email", "push", "feed", "websocket"})
            if set(updated) != set(setting.channels):
                setting.channels = updated
                setting.save()


def reverse_add_channels(apps, schema_editor):
    NotificationSetting = apps.get_model("notifications", "NotificationSetting")
    for setting in NotificationSetting.objects.all():
        if setting.channels:
            setting.channels = [c for c in setting.channels if c in ("email", "push")]
            setting.save()


class Migration(migrations.Migration):

    dependencies = [
        ("notifications", "0019_alter_notificationsetting_notification_type"),
    ]

    operations = [
        migrations.AlterField(
            model_name="notificationsetting",
            name="channels",
            field=ArrayField(
                base_field=models.CharField(
                    choices=[
                        ("email", "email"),
                        ("push", "push"),
                        ("feed", "feed"),
                        ("websocket", "websocket"),
                    ],
                    max_length=64,
                ),
                default=["email", "push", "feed", "websocket"],
                null=True,
                size=None,
            ),
        ),
        migrations.AlterField(
            model_name="notificationsetting",
            name="notification_type",
            field=models.CharField(
                choices=[
                    ("lending_request", "lending_request"),
                    ("lending_request_status_update", "lending_request_status_update"),
                    ("announcement", "announcement"),
                    ("restricted_mail_sent", "restricted_mail_sent"),
                    ("weekly_mail", "weekly_mail"),
                    ("event_bump", "event_bump"),
                    ("event_admin_registration", "event_admin_registration"),
                    ("event_admin_unregistration", "event_admin_unregistration"),
                    ("event_payment_overdue", "event_payment_overdue"),
                    ("meeting_invite", "meeting_invite"),
                    ("meeting_invitation_reminder", "meeting_invitation_reminder"),
                    ("penalty_creation", "penalty_creation"),
                    ("comment_reply", "comment_reply"),
                    ("registration_reminder", "registration_reminder"),
                    ("survey_created", "survey_created"),
                    ("event_payment_overdue_creator", "event_payment_overdue_creator"),
                    ("company_interest_created", "company_interest_created"),
                    ("inactive_warning", "inactive_warning"),
                    ("deleted_warning", "deleted_warning"),
                    ("activity", "activity"),
                    ("article_comment", "article_comment"),
                    ("follow_reminder", "follow_reminder"),
                    ("system_announcement", "system_announcement"),
                ],
                max_length=64,
            ),
        ),
        migrations.RunPython(
            add_new_channels_to_existing,
            reverse_add_channels,
        ),
    ]
