from unittest import mock

from rest_framework.exceptions import ValidationError

from lego.apps.files.constants import DOCUMENT, IMAGE
from lego.apps.files.fields import FileField, ImageField
from lego.apps.files.models import File
from lego.utils.test_utils import BaseTestCase


class FileFieldTestCase(BaseTestCase):
    fixtures = ["test_users.yaml", "test_files.yaml"]

    def setUp(self):
        self.field = FileField()
        self.image_field = FileField(allowed_types=[IMAGE])
        self.file = File.objects.get(key="abakus.png")

    def test_options(self):
        field = FileField(allowed_types=["image"])
        self.assertEqual(field.allowed_types, ["image"])

    @mock.patch("lego.apps.files.fields.storage.generate_signed_url")
    def test_to_representation(self, mock_generate_signed_url):
        file_mock = mock.Mock()
        self.assertEqual(
            self.field.to_representation(file_mock),
            mock_generate_signed_url.return_value,
        )
        mock_generate_signed_url.assert_called_once_with(File.bucket, file_mock.pk)

    def test_to_internal_value(self):
        self.assertRaises(ValidationError, self.field.to_internal_value, "file.png")
        self.assertRaises(ValidationError, self.field.to_internal_value, "file.png:")
        self.assertRaises(
            ValidationError, self.field.to_internal_value, "file.png:token:"
        )

        self.assertEqual(self.field.to_internal_value("abakus.png:token"), self.file)
        self.assertRaises(
            ValidationError, self.field.to_internal_value, "abakus.png:_token"
        )

    def test_to_internal_value_rejects_pending_upload(self):
        pending_file = File.objects.get(key="pending_file.png")
        with self.assertRaises(ValidationError) as ctx:
            self.field.to_internal_value("pending_file.png:pending_token")
        self.assertEqual(ctx.exception.detail[0].code, "not_ready")

    def test_to_internal_value_rejects_wrong_type(self):
        with self.assertRaises(ValidationError) as ctx:
            self.image_field.to_internal_value("contract.pdf:doc_token")
        self.assertEqual(ctx.exception.detail[0].code, "wrong_type")

    def test_to_internal_value_accepts_correct_type(self):
        self.assertEqual(
            self.image_field.to_internal_value("abakus.png:token"), self.file
        )

    def test_to_internal_value_no_type_restriction(self):
        doc_file = File.objects.get(key="contract.pdf")
        self.assertEqual(
            self.field.to_internal_value("contract.pdf:doc_token"), doc_file
        )


class ImageFieldTestCase(BaseTestCase):
    fixtures = ["test_users.yaml", "test_files.yaml"]

    def setUp(self):
        self.field = ImageField()

    def test_image_field_rejects_document(self):
        with self.assertRaises(ValidationError) as ctx:
            self.field.to_internal_value("contract.pdf:doc_token")
        self.assertEqual(ctx.exception.detail[0].code, "wrong_type")

    def test_image_field_accepts_image(self):
        image_file = File.objects.get(key="abakus.png")
        self.assertEqual(
            self.field.to_internal_value("abakus.png:token"), image_file
        )
