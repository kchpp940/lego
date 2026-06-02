from django.contrib.contenttypes.models import ContentType
from django.db.models import signals

from structlog import get_logger

from lego.apps.files.models import FileReference

log = get_logger()


def post_delete_cleanup_references(sender, instance, **kwargs):
    """
    When a business object that may hold file references is deleted,
    clean up all FileReference rows pointing to it.
    This signal should be connected per-model in each app's apps.py or signals.py.
    """
    content_type = ContentType.objects.get_for_model(sender)
    deleted, _ = FileReference.objects.filter(
        content_type=content_type, object_id=instance.pk
    ).delete()
    if deleted:
        log.info(
            "file_references_cleaned_on_delete",
            content_type=content_type.model,
            object_id=instance.pk,
            deleted_count=deleted,
        )


def register_post_delete_cleanup(model):
    """
    Convenience helper: connect post_delete_cleanup_references to a model.
    """
    signals.post_delete.connect(post_delete_cleanup_references, sender=model, weak=False)
