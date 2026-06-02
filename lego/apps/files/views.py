from django.contrib.contenttypes.models import ContentType
from rest_framework import (
    decorators,
    exceptions,
    permissions,
    renderers,
    status,
    viewsets,
)
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from lego.apps.events.models import Event
from lego.apps.files.exceptions import UnknownFileType
from lego.apps.files.models import File, FileReference
from lego.apps.permissions.constants import EDIT

from .serializers import (
    FileReferenceSerializer,
    FileSaveForUseSerializer,
    FileUploadSerializer,
)
from .utils import prepare_file_upload
from .validators import KEY_REGEX_RAW


class FileViewSet(viewsets.GenericViewSet):
    permission_classes = [permissions.IsAuthenticated]
    renderer_classes = [renderers.JSONRenderer]
    queryset = File.objects.all()
    serializer_class = FileUploadSerializer
    lookup_field = "key"
    lookup_value_regex = KEY_REGEX_RAW

    def create(self, request, *args, **kwargs):
        """
        Upload new file. This method returns instructions to the client on how to upload the file.
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        key = serializer.validated_data["key"]
        public = serializer.validated_data.get("public", None)

        try:
            file_key, url, fields, token = prepare_file_upload(
                key, request.user, public
            )
        except UnknownFileType as e:
            raise exceptions.ParseError from e

        return Response(
            {"url": url, "file_key": file_key, "file_token": token, "fields": fields},
            status=status.HTTP_201_CREATED,
        )

    @decorators.action(
        detail=True,
        methods=["PATCH"],
        permission_classes=[permissions.IsAuthenticated],
    )
    def imagegallery(self, request, *args, **kwargs):
        if request.user.has_perm(EDIT, Event) is False:
            raise PermissionDenied()
        file = self.get_object()
        serializer = FileSaveForUseSerializer(file, data=request.data)
        if serializer.is_valid(raise_exception=True):
            serializer.save()
            return Response(data=serializer.data, status=status.HTTP_200_OK)
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @decorators.action(
        detail=True,
        methods=["GET"],
        permission_classes=[permissions.AllowAny],
        authentication_classes=[],
    )
    def upload_success(self, request, *args, **kwargs):
        """
        The client is redirected to this view when a upload succeeds. This view will inform the
        client with necessary data to change a file on a instance.
        """
        instance = self.get_object()
        instance.upload_done()
        return Response({})

    @decorators.action(
        detail=True,
        methods=["GET"],
        permission_classes=[permissions.IsAuthenticated],
    )
    def references(self, request, *args, **kwargs):
        """
        Admin endpoint to get all references for a file.
        Returns a list of objects that are currently using this file,
        including object type, object id, usage context, timestamps,
        object title/name, and orphan status.

        Query params:
        - show_orphans=true: Include orphan references (object no longer exists)
        - purge_orphans=true: Remove orphan references before returning results
        """
        if not request.user.is_staff:
            raise PermissionDenied()

        file = self.get_object()
        references = file.get_references().select_related("content_type")

        show_orphans = request.query_params.get("show_orphans", "false").lower() == "true"
        purge_orphans = request.query_params.get("purge_orphans", "false").lower() == "true"

        if purge_orphans:
            purged = File.purge_orphan_references(file=file)

        valid_refs = []
        for ref in references:
            try:
                exists = ref.content_object is not None
            except Exception:
                exists = False

            if exists or show_orphans:
                valid_refs.append(ref)

        serializer = FileReferenceSerializer(valid_refs, many=True)
        data = serializer.data

        if purge_orphans:
            return Response({"purged_count": purged, "references": data})
        return Response(data)

    @decorators.action(
        detail=False,
        methods=["POST"],
        permission_classes=[permissions.IsAuthenticated],
    )
    def purge_orphans(self, request, *args, **kwargs):
        """
        Admin endpoint to purge all orphan FileReference rows
        where the referenced business object no longer exists.
        """
        if not request.user.is_staff:
            raise PermissionDenied()

        purged_count = File.purge_orphan_references()
        return Response(
            {"purged_count": purged_count},
            status=status.HTTP_200_OK,
        )
