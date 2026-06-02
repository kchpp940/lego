from django.apps import AppConfig


class FilesConfig(AppConfig):
    name = "lego.apps.files"

    def ready(self):
        from django.apps import apps

        from lego.apps.files.models import FileField
        from lego.apps.files.signals import register_post_delete_cleanup

        for model in apps.get_models():
            has_file_field = any(
                isinstance(f, FileField) for f in model._meta.get_fields()
            )
            if has_file_field:
                register_post_delete_cleanup(model)
