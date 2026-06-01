from unittest import mock

from rest_framework.exceptions import PermissionDenied

from lego.apps.files.constants import DOCUMENT, IMAGE, PENDING_UPLOAD, READY
from lego.apps.files.exceptions import UnknownFileType
from lego.apps.files.models import File
from lego.apps.files.serializers import FileSaveForUseSerializer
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

    def test_create_file_rejects_unknown_type(self):
        with self.assertRaises(UnknownFileType):
            File.create_file("abakus.mp3", User.objects.get(id=1), True)

    @mock.patch("lego.apps.files.models.storage.key_exists", return_value=True)
    def test_upload_done_transitions_pending_to_ready(self, mock_key_exists):
        file = File.objects.get(key="pending_file.png")
        self.assertEqual(file.state, PENDING_UPLOAD)
        file.upload_done()
        file.refresh_from_db()
        self.assertEqual(file.state, READY)

    @mock.patch("lego.apps.files.models.storage.key_exists", return_value=False)
    def test_upload_done_stays_pending_when_not_on_remote(self, mock_key_exists):
        file = File.objects.get(key="pending_file.png")
        self.assertEqual(file.state, PENDING_UPLOAD)
        file.upload_done()
        file.refresh_from_db()
        self.assertEqual(file.state, PENDING_UPLOAD)

    @mock.patch("lego.apps.files.models.storage.key_exists", return_value=True)
    def test_upload_done_no_op_when_already_ready(self, mock_key_exists):
        file = File.objects.get(key="abakus.png")
        self.assertEqual(file.state, READY)
        file.upload_done()
        file.refresh_from_db()
        self.assertEqual(file.state, READY)
        mock_key_exists.assert_not_called()


class FileSaveForUseSerializerTestCase(BaseTestCase):
    fixtures = ["test_users.yaml", "test_files.yaml"]

    def test_serializer_accepts_image_for_gallery(self):
        file = File.objects.get(key="abakus.png")
        serializer = FileSaveForUseSerializer(
            file, data={"token": "token", "save_for_use": True}, allowed_types=[IMAGE]
        )
        self.assertTrue(serializer.is_valid())

    def test_serializer_rejects_document_for_gallery(self):
        file = File.objects.get(key="contract.pdf")
        serializer = FileSaveForUseSerializer(
            file, data={"token": "doc_token", "save_for_use": True}, allowed_types=[IMAGE]
        )
        self.assertFalse(serializer.is_valid())

    def test_serializer_accepts_document_with_document_allowed(self):
        file = File.objects.get(key="contract.pdf")
        serializer = FileSaveForUseSerializer(
            file, data={"token": "doc_token", "save_for_use": True}, allowed_types=[DOCUMENT]
        )
        self.assertTrue(serializer.is_valid())

    def test_serializer_requires_allowed_types_argument(self):
        file = File.objects.get(key="contract.pdf")
        with self.assertRaises(TypeError) as ctx:
            FileSaveForUseSerializer(
                file, data={"token": "doc_token", "save_for_use": True}
            )
        self.assertIn("allowed_types", str(ctx.exception))

    def test_serializer_rejects_pending_upload(self):
        file = File.objects.get(key="pending_file.png")
        serializer = FileSaveForUseSerializer(
            file, data={"token": "pending_token", "save_for_use": True}, allowed_types=[IMAGE]
        )
        self.assertFalse(serializer.is_valid())

    def test_serializer_rejects_wrong_token(self):
        file = File.objects.get(key="abakus.png")
        with self.assertRaises(PermissionDenied):
            serializer = FileSaveForUseSerializer(
                file, data={"token": "wrong_token", "save_for_use": True}, allowed_types=[IMAGE]
            )
            serializer.is_valid(raise_exception=True)
