from lego.apps.files.models import File, FileReference, sync_content_image_references, sync_file_reference
from lego.apps.files.serializers import FileReferenceSerializer
from lego.apps.users.models import User
from lego.utils.test_utils import BaseTestCase


class SyncFileReferenceTestCase(BaseTestCase):
    fixtures = ["test_users.yaml", "test_files.yaml"]

    def setUp(self):
        FileReference.objects.all().delete()

    def test_sync_adds_reference(self):
        file = File.objects.get(key="abakus.png")
        user = User.objects.get(id=1)
        sync_file_reference(user, "picture", "user_picture", old_file=None, new_file=file)
        self.assertEqual(
            FileReference.objects.filter(file=file, usage_context="user_picture").count(), 1
        )

    def test_sync_removes_old_reference_on_replace(self):
        file1 = File.objects.get(key="abakus.png")
        file2 = File.objects.get(key="abakus.jpg")
        user = User.objects.get(id=1)
        sync_file_reference(user, "picture", "user_picture", old_file=None, new_file=file1)
        sync_file_reference(user, "picture", "user_picture", old_file=file1, new_file=file2)
        self.assertEqual(
            FileReference.objects.filter(file=file1, usage_context="user_picture").count(), 0
        )
        self.assertEqual(
            FileReference.objects.filter(file=file2, usage_context="user_picture").count(), 1
        )

    def test_sync_clears_reference_when_null(self):
        file = File.objects.get(key="abakus.png")
        user = User.objects.get(id=1)
        sync_file_reference(user, "picture", "user_picture", old_file=None, new_file=file)
        sync_file_reference(user, "picture", "user_picture", old_file=file, new_file=None)
        self.assertEqual(
            FileReference.objects.filter(file=file, usage_context="user_picture").count(), 0
        )

    def test_sync_no_change_when_same_file(self):
        file = File.objects.get(key="abakus.png")
        user = User.objects.get(id=1)
        sync_file_reference(user, "picture", "user_picture", old_file=None, new_file=file)
        sync_file_reference(user, "picture", "user_picture", old_file=file, new_file=file)
        self.assertEqual(
            FileReference.objects.filter(file=file, usage_context="user_picture").count(), 1
        )

    def test_sync_both_none_is_noop(self):
        user = User.objects.get(id=1)
        sync_file_reference(user, "picture", "user_picture", old_file=None, new_file=None)
        self.assertEqual(FileReference.objects.count(), 0)


class SyncContentImageReferencesTestCase(BaseTestCase):
    fixtures = ["test_users.yaml", "test_files.yaml"]

    def setUp(self):
        FileReference.objects.all().delete()

    def test_add_references_from_content(self):
        file = File.objects.get(key="abakus.png")
        file.state = "ready"
        file.public = True
        file.file_type = "image"
        file.save()
        user = User.objects.get(id=1)
        html = f'<p><img data-file-key="{file.key}"/></p>'
        sync_content_image_references(user, html, "article_attachment", old_content_html="")
        self.assertEqual(
            FileReference.objects.filter(file=file, usage_context="article_attachment").count(), 1
        )

    def test_remove_reference_when_key_removed_from_content(self):
        file = File.objects.get(key="abakus.png")
        file.state = "ready"
        file.public = True
        file.file_type = "image"
        file.save()
        user = User.objects.get(id=1)
        old_html = f'<p><img data-file-key="{file.key}"/></p>'
        sync_content_image_references(user, old_html, "article_attachment", old_content_html="")
        self.assertEqual(FileReference.objects.filter(file=file).count(), 1)

        new_html = "<p>no images</p>"
        sync_content_image_references(user, new_html, "article_attachment", old_content_html=old_html)
        self.assertEqual(FileReference.objects.filter(file=file).count(), 0)

    def test_diff_add_and_remove_simultaneously(self):
        file1 = File.objects.get(key="abakus.png")
        file1.state = "ready"
        file1.public = True
        file1.file_type = "image"
        file1.save()
        file2 = File.objects.get(key="abakus.jpg")
        file2.state = "ready"
        file2.public = True
        file2.file_type = "image"
        file2.save()
        user = User.objects.get(id=1)

        old_html = f'<p><img data-file-key="{file1.key}"/></p>'
        sync_content_image_references(user, old_html, "article_attachment", old_content_html="")

        new_html = f'<p><img data-file-key="{file2.key}"/></p>'
        sync_content_image_references(user, new_html, "article_attachment", old_content_html=old_html)

        self.assertEqual(
            FileReference.objects.filter(file=file1, usage_context="article_attachment").count(), 0
        )
        self.assertEqual(
            FileReference.objects.filter(file=file2, usage_context="article_attachment").count(), 1
        )

    def test_empty_new_content_removes_all(self):
        file = File.objects.get(key="abakus.png")
        file.state = "ready"
        file.public = True
        file.file_type = "image"
        file.save()
        user = User.objects.get(id=1)
        old_html = f'<p><img data-file-key="{file.key}"/></p>'
        sync_content_image_references(user, old_html, "article_attachment", old_content_html="")

        sync_content_image_references(user, "", "article_attachment", old_content_html=old_html)
        self.assertEqual(FileReference.objects.filter(file=file).count(), 0)

    def test_fallback_to_db_refs_when_old_content_not_provided(self):
        file = File.objects.get(key="abakus.png")
        file.state = "ready"
        file.public = True
        file.file_type = "image"
        file.save()
        user = User.objects.get(id=1)

        html_with_key = f'<p><img data-file-key="{file.key}"/></p>'
        sync_content_image_references(user, html_with_key, "article_attachment")

        html_without_key = "<p>no images</p>"
        sync_content_image_references(user, html_without_key, "article_attachment")

        self.assertEqual(FileReference.objects.filter(file=file).count(), 0)

    def test_multiple_images_in_content(self):
        file1 = File.objects.get(key="abakus.png")
        file1.state = "ready"
        file1.public = True
        file1.file_type = "image"
        file1.save()
        file2 = File.objects.get(key="abakus.jpg")
        file2.state = "ready"
        file2.public = True
        file2.file_type = "image"
        file2.save()
        user = User.objects.get(id=1)

        html = f'<p><img data-file-key="{file1.key}"/><img data-file-key="{file2.key}"/></p>'
        sync_content_image_references(user, html, "article_attachment", old_content_html="")
        self.assertEqual(FileReference.objects.filter(usage_context="article_attachment").count(), 2)

        html_one_removed = f'<p><img data-file-key="{file2.key}"/></p>'
        sync_content_image_references(user, html_one_removed, "article_attachment", old_content_html=html)
        self.assertEqual(FileReference.objects.filter(file=file1, usage_context="article_attachment").count(), 0)
        self.assertEqual(FileReference.objects.filter(file=file2, usage_context="article_attachment").count(), 1)


class FileReferencePostDeleteTestCase(BaseTestCase):
    fixtures = ["test_users.yaml", "test_files.yaml"]

    def setUp(self):
        FileReference.objects.all().delete()

    def test_references_cleaned_on_user_delete(self):
        file = File.objects.get(key="abakus.png")
        user = User.objects.get(id=1)
        file.add_reference(user, "user_picture")
        self.assertEqual(FileReference.objects.filter(file=file).count(), 1)
        user.delete(force=True)
        self.assertEqual(FileReference.objects.filter(file=file).count(), 0)

    def test_multiple_references_cleaned_on_delete(self):
        file = File.objects.get(key="abakus.png")
        user = User.objects.get(id=1)
        file.add_reference(user, "user_picture")
        file.add_reference(user, "user_picture_secondary")
        self.assertEqual(FileReference.objects.filter(object_id=user.id).count(), 2)
        user.delete(force=True)
        self.assertEqual(FileReference.objects.filter(object_id=user.id).count(), 0)


class OrphanReferenceTestCase(BaseTestCase):
    fixtures = ["test_users.yaml", "test_files.yaml"]

    def setUp(self):
        FileReference.objects.all().delete()

    def test_serializer_object_exists_true_for_valid_reference(self):
        file = File.objects.get(key="abakus.png")
        user = User.objects.get(id=1)
        file.add_reference(user, "user_picture")
        ref = FileReference.objects.get(file=file, object_id=user.id)
        serializer = FileReferenceSerializer(ref)
        self.assertTrue(serializer.data["object_exists"])
        self.assertEqual(serializer.data["object_title"], user.username)

    def test_serializer_object_exists_false_for_orphan(self):
        file = File.objects.get(key="abakus.png")
        user = User.objects.get(id=1)
        file.add_reference(user, "user_picture")
        user.delete(force=True)
        ref = FileReference.objects.get(file=file, object_id=1)
        serializer = FileReferenceSerializer(ref)
        self.assertFalse(serializer.data["object_exists"])
        self.assertIsNone(serializer.data["object_title"])

    def test_purge_orphan_references_system_wide(self):
        file = File.objects.get(key="abakus.png")
        user1 = User.objects.get(id=1)
        user2 = User.objects.get(id=2)
        file.add_reference(user1, "user_picture")
        file.add_reference(user2, "user_picture")
        self.assertEqual(FileReference.objects.count(), 2)

        user1.delete(force=True)
        self.assertEqual(FileReference.objects.count(), 2)

        purged = File.purge_orphan_references()
        self.assertEqual(purged, 1)
        self.assertEqual(FileReference.objects.count(), 1)
        self.assertTrue(
            FileReference.objects.filter(
                file=file, object_id=user2.id
            ).exists()
        )

    def test_purge_orphan_references_for_specific_file(self):
        file1 = File.objects.get(key="abakus.png")
        file2 = File.objects.get(key="abakus.jpg")
        user1 = User.objects.get(id=1)
        user2 = User.objects.get(id=2)
        file1.add_reference(user1, "user_picture")
        file2.add_reference(user2, "user_picture")
        self.assertEqual(FileReference.objects.count(), 2)

        user1.delete(force=True)
        self.assertEqual(FileReference.objects.count(), 2)

        purged = File.purge_orphan_references(file=file1)
        self.assertEqual(purged, 1)
        self.assertEqual(FileReference.objects.count(), 1)
        self.assertTrue(
            FileReference.objects.filter(
                file=file2, object_id=user2.id
            ).exists()
        )

    def test_purge_garbage_calls_purge_orphan_references(self):
        file = File.objects.get(key="abakus.png")
        user = User.objects.get(id=1)
        file.add_reference(user, "user_picture")
        user.delete(force=True)
        self.assertEqual(FileReference.objects.count(), 1)

        File.purge_garbage()
        self.assertEqual(FileReference.objects.count(), 0)

    def test_serializer_returns_object_title_for_title_models(self):
        from lego.apps.articles.models import Article

        file = File.objects.get(key="abakus.png")
        article = Article.objects.create(
            title="Test Article",
            description="Test",
            text="<p>Test</p>",
            created_by=User.objects.get(id=1),
        )
        file.add_reference(article, "article_cover")

        ref = FileReference.objects.get(file=file, object_id=article.id)
        serializer = FileReferenceSerializer(ref)
        self.assertTrue(serializer.data["object_exists"])
        self.assertEqual(serializer.data["object_title"], "Test Article")

    def test_serializer_returns_fallback_title_when_no_title_field(self):
        from django.contrib.contenttypes.models import ContentType

        file = File.objects.get(key="abakus.png")
        user = User.objects.get(id=1)
        file.add_reference(user, "user_picture")

        ref = FileReference.objects.get(file=file, object_id=user.id)
        with self.settings(USERNAME_FIELD="id"):
            serializer = FileReferenceSerializer(ref)
            content_type_model = ContentType.objects.get_for_model(user).model
            expected_fallback = f"{content_type_model} #{user.id}"
            self.assertIn("#", serializer.data["object_title"])
