from oauth2_provider.models import AccessToken
from rest_framework import permissions
from rest_framework.exceptions import PermissionDenied

from lego.apps.permissions.permissions import PermissionHandler
from lego.apps.users.views.users import UsersViewSet


class OAuthTokenScopePermission(permissions.BasePermission):
    """
    Enforce OAuth2 token scope restrictions.
    - "all" scope grants full access
    - "user" scope is ONLY allowed on UsersViewSet.oauth2_userdata action
    - Non-OAuth2 requests are not affected
    """

    message = "Insufficient scope for this request."
    code = "insufficient_scope"

    def has_permission(self, request, view):
        token = request.auth
        if not isinstance(token, AccessToken):
            return True

        if token.allow_scopes(["all"]):
            return True

        if (
            token.allow_scopes(["user"])
            and view.__class__ is UsersViewSet
            and getattr(view, "action", None) == "oauth2_userdata"
        ):
            return True

        raise PermissionDenied(detail=self.message, code=self.code)


class APIApplicationPermissionHandler(PermissionHandler):
    force_queryset_filtering = True

    def filter_queryset(self, user, queryset, **kwargs):
        if user.is_authenticated:
            return queryset.filter(user=user)
        return queryset.none()
