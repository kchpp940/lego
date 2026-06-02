from unittest import mock

from lego.apps.files.exceptions import UnknownFileType
from lego.apps.files.models import File, FileReference
from lego.apps.users.models import User
from lego.utils.test_utils import BaseTestCase


class FileModelTestCase(BaseTestCase):
    fixtures = ["test_users.yaml", "test_files.yaml"]

    def test_get_file_type(self):
        self.assertEqual(File.get_file_type("abakus.png"), "image")
        self.assertEqual(File.get_file_type("abakus.jpg"), "image")
        self.assertEqual(File.get_file_type("abakus.pdf"), "document")
        self.assertRaises(UnknownFileType, File.get_file_type, "abakus.mp3")

    def test_get_file_token(self):
        file = File.objects.get(key="abakus.png")
        self.assertEqual(file.get_file_token(), "abakus.png:token")

    @mock.patch(
        "lego.apps.files.models.storage.get_available_name", return_value="abakus-1.png"
    )
    @mock.patch(
        "lego.apps.files.models.get_random_string", return_value="random_string"
    )
    def test_create_file(self, mock_get_random_string, mock_get_available_name):
        file = File.create_file("abakus.png", User.objects.get(id=1), True)

        self.assertEqual(file.key, mock_get_available_name.return_value)
        self.assertEqual(file.token, mock_get_random_string.return_value)
        self.assertEqual(file.file_type, "image")
        self.assertEqual(file.user_id, 1)


class FileReferenceTestCase(BaseTestCase):
    fixtures = ["test_users.yaml", "test_files.yaml"]

    def test_add_reference(self):
        file = File.objects.get(key="abakus.png")
        user = User.objects.get(id=1)

        file.add_reference(user, "user_picture")

        reference = FileReference.objects.get(file=file, object_id=user.id)
        self.assertEqual(reference.usage_context, "user_picture")
        self.assertEqual(reference.content_type.model, "user")

    def test_remove_reference(self):
        file = File.objects.get(key="abakus.png")
        user = User.objects.get(id=1)

        file.add_reference(user, "user_picture")
        self.assertEqual(FileReference.objects.count(), 1)

        file.remove_reference(user, "user_picture")
        self.assertEqual(FileReference.objects.count(), 0)

    def test_get_references(self):
        file = File.objects.get(key="abakus.png")
        user = User.objects.get(id=1)

        file.add_reference(user, "user_picture")

        references = file.get_references()
        self.assertEqual(references.count(), 1)
        self.assertEqual(references[0].usage_context, "user_picture")

    def test_reference_unique_constraint(self):
        file = File.objects.get(key="abakus.png")
        user = User.objects.get(id=1)

        file.add_reference(user, "user_picture")
        file.add_reference(user, "user_picture")

        self.assertEqual(FileReference.objects.count(), 1)

    def test_remove_reference_no_match(self):
        file = File.objects.get(key="abakus.png")
        user = User.objects.get(id=1)

        file.remove_reference(user, "user_picture")
        self.assertEqual(FileReference.objects.count(), 0)
