from oauth2_provider.contrib.rest_framework import OAuth2Authentication
from structlog import get_logger

log = get_logger()


class Authentication(OAuth2Authentication):
    """
    Attach the OAuth2 user to the log context.
    Scope-based access control is enforced by OAuthTokenScopePermission.
    """

    def authenticate(self, request):
        authentication = super().authenticate(request)

        if not authentication:
            return None

        user, token = authentication
        log.bind(current_user=user.id)

        return authentication
