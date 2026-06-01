from django.conf import settings
from django.shortcuts import resolve_url

from .models import File
from .storage import storage


def prepare_file_upload(key, user, public):
    file = File.create_file(key, user, public)
    url = resolve_url("api:v1:file-upload-success", file.key)
    redirect_url = f"{settings.SERVER_URL}{url}?token={file.token}"
    signed_post = storage.generate_upload_url(file.bucket, file.key, redirect_url)

    return file.key, signed_post["url"], signed_post["fields"], file.get_file_token()
