from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("events", "0047_alter_event_event_type"),
    ]

    operations = [
        migrations.CreateModel(
            name="RegistrationStatusLog",
            fields=[
                (
                    "id",
                    models.AutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(auto_now_add=True, verbose_name="created at"),
                ),
                (
                    "updated_at",
                    models.DateTimeField(auto_now=True, verbose_name="updated at"),
                ),
                ("deleted", models.BooleanField(default=False, verbose_name="deleted")),
                (
                    "log_type",
                    models.CharField(
                        choices=[
                            ("registration_status", "registration_status"),
                            ("pool_change", "pool_change"),
                            ("payment_status", "payment_status"),
                            ("admin_operation", "admin_operation"),
                            ("bump", "bump"),
                        ],
                        db_index=True,
                        max_length=30,
                    ),
                ),
                (
                    "reason",
                    models.CharField(
                        choices=[
                            ("user_register", "user_register"),
                            ("user_unregister", "user_unregister"),
                            ("admin_register", "admin_register"),
                            ("admin_unregister", "admin_unregister"),
                            ("admin_update_payment", "admin_update_payment"),
                            ("bump_from_waitlist", "bump_from_waitlist"),
                            ("moved_to_waitlist", "moved_to_waitlist"),
                            ("pool_rebalance", "pool_rebalance"),
                            ("payment_initiated", "payment_initiated"),
                            ("payment_succeeded", "payment_succeeded"),
                            ("payment_failed", "payment_failed"),
                            ("payment_canceled", "payment_canceled"),
                            ("payment_refunded", "payment_refunded"),
                            ("registration_pending", "registration_pending"),
                            ("registration_succeeded", "registration_succeeded"),
                            ("registration_failed", "registration_failed"),
                            ("unregistration_pending", "unregistration_pending"),
                            ("unregistration_succeeded", "unregistration_succeeded"),
                            ("unregistration_failed", "unregistration_failed"),
                            ("early_bump", "early_bump"),
                            ("pool_creation_bump", "pool_creation_bump"),
                            ("presence_changed", "presence_changed"),
                        ],
                        db_index=True,
                        max_length=50,
                    ),
                ),
                ("description", models.TextField(blank=True, default="")),
                ("old_value", models.CharField(blank=True, max_length=100, null=True)),
                ("new_value", models.CharField(blank=True, max_length=100, null=True)),
                (
                    "source",
                    models.CharField(
                        choices=[
                            ("registration_method", "registration_method"),
                            ("pool_job", "pool_job"),
                            ("payment_initiate", "payment_initiate"),
                            ("payment_query", "payment_query"),
                            ("payment_webhook", "payment_webhook"),
                            ("admin_action", "admin_action"),
                            ("unknown", "unknown"),
                        ],
                        default="unknown",
                        db_index=True,
                        max_length=30,
                    ),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="created_registration_status_logs",
                        to="users.user",
                    ),
                ),
                (
                    "event",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="registration_status_logs",
                        to="events.event",
                    ),
                ),
                (
                    "registration",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="timeline_events",
                        to="events.registration",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="registration_status_logs",
                        to="users.user",
                    ),
                ),
            ],
            options={
                "verbose_name": "Registration Status Log",
                "verbose_name_plural": "Registration Status Logs",
                "ordering": ["created_at"],
                "indexes": [
                    models.Index(fields=["registration", "created_at"]),
                    models.Index(fields=["event", "created_at"]),
                ],
            },
        ),
    ]
