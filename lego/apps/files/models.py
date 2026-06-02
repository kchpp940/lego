from datetime import timedelta
from mimetypes import guess_type
from typing import Any

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models, transaction
from django.utils import timezone
from django.utils.crypto import get_random_string

from structlog import get_logger, threadlocal

from lego.apps.files.exceptions import UnknownFileType
from lego.utils.models import TimeStampModel

from .constants import DOCUMENT, FILE_STATES, FILE_TYPES, IMAGE, PENDING_UPLOAD, READY
from .storage import storage
from .validators import key_validator

log = get_logger()


class File(TimeStampModel):
    key = models.CharField(max_length=200, validators=[key_validator], primary_key=True)
    state = models.CharField(max_length=24, choices=FILE_STATES, default=PENDING_UPLOAD)
    file_type = models.CharField(max_length=24, choices=FILE_TYPES)
    token = models.CharField(max_length=32)
    save_for_use = models.BooleanField(default=False, null=False)
    user = models.ForeignKey(
        "users.User",
        related_name="uploaded_files",
        null=True,
        on_delete=models.SET_NULL,
    )
    bucket = getattr(settings, "AWS_S3_BUCKET", None)
    public = models.BooleanField(default=False, null=False)

    def upload_done(self):
        with threadlocal.tmp_bind(log, file=self.key) as tmp_log:
            if self.exist_on_remote():
                self.state = READY
                self.save()
                tmp_log.info("file_upload_state_success")
            else:
                tmp_log.warn("file_upload_state_failure", reason="not_on_remote")

    def exist_on_remote(self):
        return storage.key_exists(self.bucket, self.key)

    @classmethod
    def create_file(cls, key, user, public):
        with transaction.atomic():
            key_exists = cls.objects.filter(key=key).exists()
            key_storage_name = storage.get_available_name(
                cls.bucket, key, force_name_change=key_exists
            )
            file_token = get_random_string(32)
            file = cls.objects.create(
                key=key_storage_name,
                file_type=cls.get_file_type(key_storage_name),
                token=file_token,
                user=user,
                public=public,
            )
            log.info("file_upload_new", user_key=key, file=key_storage_name)
            return file

    @classmethod
    def purge_garbage(cls):
        """
        Purge stale files from DB.
        """
        stale_threshold = timezone.now() - timedelta(hours=12)
        garbage = cls.objects.filter(
            state=PENDING_UPLOAD, created_at__lte=stale_threshold
        )
        result = garbage.delete()
        log.info(
            "file_purge_garbage", row_count=result[1], stale_threshold=stale_threshold
        )
        cls.purge_orphan_references()

    @classmethod
    def purge_orphan_references(cls, file=None):
        """
        Remove all FileReference rows where the referenced business object
        no longer exists in the database.

        :param file: If provided, only purge orphan references for this file.
                     If None, purge all orphan references system-wide.
        :return: Number of orphan references deleted.
        """
        from django.contrib.contenttypes.models import ContentType

        queryset = FileReference.objects.all()
        if file is not None:
            queryset = queryset.filter(file=file)

        refs_to_delete = []
        for ref in queryset.select_related("content_type").iterator():
            try:
                if ref.content_object is None:
                    refs_to_delete.append(ref.pk)
            except Exception:
                refs_to_delete.append(ref.pk)

        if refs_to_delete:
            deleted, _ = FileReference.objects.filter(pk__in=refs_to_delete).delete()
            log.info(
                "purge_orphan_references",
                deleted_count=deleted,
                file_key=file.key if file else None,
            )
            return deleted

        return 0

    @classmethod
    def get_file_type(cls, file_name):
        """
        Extract file type from a file name.
        """
        mime_type, encoding = guess_type(file_name)
        known_mime_types = {
            "image/jpeg": IMAGE,
            "image/png": IMAGE,
            "image/gif": IMAGE,
            "application/pdf": DOCUMENT,
        }

        try:
            return known_mime_types[mime_type]
        except KeyError as e:
            log.warn("file_unknown_type", file_name=file_name, mime_type=mime_type)
            raise UnknownFileType from e

    def get_file_token(self):
        return f"{self.key}:{self.token}"

    def add_reference(self, content_object, usage_context):
        content_type = ContentType.objects.get_for_model(content_object)
        FileReference.objects.update_or_create(
            file=self,
            content_type=content_type,
            object_id=content_object.pk,
            usage_context=usage_context,
            defaults={"file": self},
        )
        log.info(
            "file_reference_added",
            file=self.key,
            content_type=content_type.model,
            object_id=content_object.pk,
            usage_context=usage_context,
        )

    def remove_reference(self, content_object, usage_context):
        content_type = ContentType.objects.get_for_model(content_object)
        deleted, _ = FileReference.objects.filter(
            file=self,
            content_type=content_type,
            object_id=content_object.pk,
            usage_context=usage_context,
        ).delete()
        if deleted:
            log.info(
                "file_reference_removed",
                file=self.key,
                content_type=content_type.model,
                object_id=content_object.pk,
                usage_context=usage_context,
            )

    def get_references(self):
        return self.references.all()


def sync_file_reference(instance, field_name, usage_context, old_file=None, new_file=None):
    """
    Synchronize file references for a single file field.
    Call this from serializer update() or view perform_update() after saving.

    :param instance: The business object that owns the file field
    :param field_name: Name of the file field on the model (used as fallback)
    :param usage_context: Explicit usage context string (e.g. 'article_cover')
    :param old_file: The previous File object (or None)
    :param new_file: The new File object (or None)
    """
    if old_file and old_file != new_file:
        old_file.remove_reference(instance, usage_context)

    if new_file and new_file != old_file:
        new_file.add_reference(instance, usage_context)


def sync_content_image_references(instance, new_content_html, usage_context, old_content_html=None):
    """
    Parse inline images from HTML content and sync references by diffing
    old vs new content explicitly.

    :param instance: The business object that owns the content
    :param new_content_html: The new HTML content string
    :param usage_context: Usage context string (e.g. 'article_attachment')
    :param old_content_html: The previous HTML content string. If None,
        falls back to comparing against existing FileReference rows in DB.
    """
    from bs4 import BeautifulSoup

    from lego.apps.files.constants import IMAGE, READY

    def _extract_file_keys(html):
        keys = set()
        if html:
            soup = BeautifulSoup(html, "html.parser")
            for img in soup.find_all("img"):
                key = img.get("data-file-key")
                if key:
                    keys.add(key)
        return keys

    new_keys = _extract_file_keys(new_content_html)

    if old_content_html is not None:
        old_keys = _extract_file_keys(old_content_html)
    else:
        existing_refs = FileReference.objects.filter(
            content_type=ContentType.objects.get_for_model(instance),
            object_id=instance.pk,
            usage_context=usage_context,
        ).select_related("file")
        old_keys = {ref.file_id for ref in existing_refs}

    keys_to_add = new_keys - old_keys
    keys_to_remove = old_keys - new_keys

    for key in keys_to_add:
        try:
            file = File.objects.get(key=key, public=True, state=READY, file_type=IMAGE)
            file.add_reference(instance, usage_context)
        except File.DoesNotExist:
            pass

    if keys_to_remove:
        content_type = ContentType.objects.get_for_model(instance)
        FileReference.objects.filter(
            content_type=content_type,
            object_id=instance.pk,
            usage_context=usage_context,
            file_id__in=keys_to_remove,
        ).delete()


class FileReference(TimeStampModel):
    """
    Tracks file references across the system.
    Stores information about which business objects are using which files.
    """

    file = models.ForeignKey(
        "files.File",
        related_name="references",
        on_delete=models.CASCADE,
    )
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE,
        related_name="file_references",
    )
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")
    usage_context = models.CharField(max_length=100)

    class Meta:
        unique_together = ("file", "content_type", "object_id", "usage_context")
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.file.key} -> {self.content_type.model}.{self.object_id} ({self.usage_context})"


class FileField(models.ForeignKey):
    """
    FileField with reasonable defaults.
    """

    def __init__(self, **kwargs: Any) -> None:
        kwargs["to"] = "files.File"
        kwargs["on_delete"] = models.SET_NULL
        kwargs["null"] = True
        super().__init__(**kwargs)
