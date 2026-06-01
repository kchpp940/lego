from datetime import timedelta

from django.utils import timezone
from oauth2_provider.models import AccessToken, Application
from rest_framework import status

from lego.apps.oauth.permissions import OAuthTokenScopePermission
from lego.apps.users.models import User
from lego.apps.users.views.users import UsersViewSet
from lego.utils.test_utils import BaseAPITestCase


class OAuthTokenScopePermissionTestCase(BaseAPITestCase):
    """Test OAuthTokenScopePermission logic directly."""

    fixtures = ["test_users.yaml"]

    def test_allows_non_oauth_requests(self):
        permission = OAuthTokenScopePermission()

        class FakeRequest:
            auth = None

        view = UsersViewSet()
        view.action = "list"
        self.assertTrue(permission.has_permission(FakeRequest(), view))

    def test_all_scope_allows_any_action(self):
        permission = OAuthTokenScopePermission()
        token = AccessToken(scope="all")

        class FakeRequest:
            auth = token

        view = UsersViewSet()
        for action in ["list", "retrieve", "oauth2_userdata", "me", "update"]:
            view.action = action
            self.assertTrue(permission.has_permission(FakeRequest(), view))

    def test_user_scope_allows_only_oauth2_userdata_on_UsersViewSet(self):
        permission = OAuthTokenScopePermission()
        token = AccessToken(scope="user")

        class FakeRequest:
            auth = token

        view = UsersViewSet()

        view.action = "oauth2_userdata"
        self.assertTrue(permission.has_permission(FakeRequest(), view))

        for action in ["list", "retrieve", "me", "update", "create"]:
            view.action = action
            with self.assertRaisesMessage(Exception, "Insufficient scope"):
                permission.has_permission(FakeRequest(), view)

    def test_user_scope_denied_on_other_viewset_classes(self):
        permission = OAuthTokenScopePermission()
        token = AccessToken(scope="user")

        class FakeRequest:
            auth = token

        class OtherViewSet:
            pass

        view = OtherViewSet()
        view.action = "oauth2_userdata"
        with self.assertRaisesMessage(Exception, "Insufficient scope"):
            permission.has_permission(FakeRequest(), view)

    def test_no_scope_denied(self):
        permission = OAuthTokenScopePermission()
        token = AccessToken(scope="")

        class FakeRequest:
            auth = token

        view = UsersViewSet()
        view.action = "oauth2_userdata"
        with self.assertRaisesMessage(Exception, "Insufficient scope"):
            permission.has_permission(FakeRequest(), view)

    def test_error_response_has_correct_format(self):
        permission = OAuthTokenScopePermission()
        token = AccessToken(scope="user")

        class FakeRequest:
            auth = token

        view = UsersViewSet()
        view.action = "list"

        from rest_framework.exceptions import PermissionDenied

        with self.assertRaises(PermissionDenied) as cm:
            permission.has_permission(FakeRequest(), view)

        self.assertEqual(cm.exception.detail, "Insufficient scope for this request.")
        self.assertEqual(cm.exception.code, "insufficient_scope")


class OAuthUserScopeIntegrationTestCase(BaseAPITestCase):
    """Test OAuth user scope access control through actual API calls."""

    fixtures = ["test_users.yaml", "test_applications.yaml"]

    def setUp(self):
        self.user = User.objects.get(id=1)
        self.application = Application.objects.get(id=1)
        self.oauth2_userdata_url = "/api/v1/users/oauth2_userdata/"
        self.me_url = "/api/v1/users/me/"
        self.users_list_url = "/api/v1/users/"

    def _create_token(self, scope):
        return AccessToken.objects.create(
            user=self.user,
            application=self.application,
            token=f"testtoken_{scope}_{timezone.now().timestamp()}",
            scope=scope,
            expires=timezone.now() + timedelta(days=1),
        )

    def _auth_headers(self, token):
        return {"HTTP_AUTHORIZATION": f"Bearer {token.token}"}

    def test_all_scope_can_access_users_list(self):
        token = self._create_token("all")
        response = self.client.get(self.users_list_url, **self._auth_headers(token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_all_scope_can_access_oauth2_userdata(self):
        token = self._create_token("all")
        response = self.client.get(self.oauth2_userdata_url, **self._auth_headers(token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("fullName", response.json())
        self.assertIn("email", response.json())

    def test_all_scope_can_access_me(self):
        token = self._create_token("all")
        response = self.client.get(self.me_url, **self._auth_headers(token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_user_scope_can_access_oauth2_userdata(self):
        token = self._create_token("user")
        response = self.client.get(self.oauth2_userdata_url, **self._auth_headers(token))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("fullName", response.json())
        self.assertIn("email", response.json())

    def test_user_scope_can_access_oauth2_userdata_without_trailing_slash_follow_redirect(self):
        token = self._create_token("user")
        url = "/api/v1/users/oauth2_userdata"
        response = self.client.get(url, **self._auth_headers(token), follow=True)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("fullName", response.json())

    def test_user_scope_denied_on_users_list_with_403(self):
        token = self._create_token("user")
        response = self.client.get(self.users_list_url, **self._auth_headers(token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_user_scope_denied_on_me_with_403(self):
        token = self._create_token("user")
        response = self.client.get(self.me_url, **self._auth_headers(token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_user_scope_denied_response_format(self):
        token = self._create_token("user")
        response = self.client.get(self.users_list_url, **self._auth_headers(token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        data = response.json()
        self.assertIsInstance(data, dict)
        self.assertIn("detail", data)
        self.assertEqual(data["detail"], "Insufficient scope for this request.")

    def test_no_scope_denied_on_oauth2_userdata_with_403(self):
        token = self._create_token("")
        response = self.client.get(self.oauth2_userdata_url, **self._auth_headers(token))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_invalid_token_unauthenticated_with_401(self):
        headers = {"HTTP_AUTHORIZATION": "Bearer invalid_token"}
        response = self.client.get(self.oauth2_userdata_url, **headers)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_no_token_unauthenticated_with_401(self):
        response = self.client.get(self.oauth2_userdata_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_session_auth_unaffected(self):
        self.client.force_login(self.user)
        response = self.client.get(self.users_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_session_auth_can_access_me(self):
        self.client.force_login(self.user)
        response = self.client.get(self.me_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_session_auth_can_access_oauth2_userdata(self):
        self.client.force_login(self.user)
        response = self.client.get(self.oauth2_userdata_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_insufficient_scope_returns_403_not_401(self):
        token = self._create_token("user")
        response_user_scope = self.client.get(self.users_list_url, **self._auth_headers(token))
        response_no_auth = self.client.get(self.users_list_url)

        self.assertEqual(response_user_scope.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response_no_auth.status_code, status.HTTP_401_UNAUTHORIZED)
