from datetime import timedelta
from secrets import token_hex
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from core.models import LoginSecurity
from mobile_accounts.models import (
    MobileAccessSettings,
    MobileSession,
    MobileUserProfile,
    mobile_digest,
)
from mobile_accounts.services import ACCESS_GROUP, SESSION_LIFETIME
from mobile_accounts.throttling import ACCOUNT_LIMIT


BASE = "/api/mobile/v1/"


class MobileSessionTestCase(APITestCase):
    def setUp(self):
        self.password = token_hex(24)
        self.user = get_user_model().objects.create_user(
            username="mobile-test", email="mobile@example.invalid", password=self.password
        )
        self.group, _ = Group.objects.get_or_create(name=ACCESS_GROUP)
        self.user.groups.add(self.group)
        self.config = MobileAccessSettings.objects.create()
        self.profile = MobileUserProfile.objects.create(
            user=self.user,
            phone="+12025550123",
            approval_status=MobileUserProfile.ApprovalStatus.APPROVED,
            email_verified_at=timezone.now(),
        )

    def login(self, **overrides):
        data = {"username": self.user.username, "password": self.password}
        return self.client.post(BASE + "auth/login/", {**data, **overrides}, format="json")

    def issue(self, **options):
        response = self.login(**options)
        self.assertEqual(response.status_code, 200)
        return response.data["token"]

    def request_session(self, token, path="auth/me/"):
        method = self.client.post if path == "auth/logout/" else self.client.get
        return method(BASE + path, HTTP_AUTHORIZATION=f"Token {token}")

    def assert_error(self, response, status, code):
        self.assertEqual(response.status_code, status)
        self.assertEqual(response.data["status"], "error")
        self.assertEqual(response.data["code"], code)
        self.assertTrue(response.data["message"])
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertNotIn("token", response.data)
        if status == 401:
            self.assertEqual(response["WWW-Authenticate"], "Token")


class MobileAuthenticationTests(MobileSessionTestCase):
    @patch("api.mobile.views.get_home_data")
    def test_contract_and_last_access(self, home):
        home.return_value = {"condicoes_home": [], "tratamentos_home": []}
        health = self.client.get(BASE + "health/")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.data["status"], "online")
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(set(response.data), {"user", "status", "token", "token_type"})
        self.assertEqual(response.data["status"], "success")
        self.assertEqual(response.data["token_type"], "Token")
        self.assertEqual(set(response.data["user"]), {"id", "username", "first_name", "last_name"})
        token = response.data["token"]
        self.profile.refresh_from_db()
        self.assertIsNotNone(self.profile.last_mobile_access)
        MobileUserProfile.objects.filter(pk=self.profile.pk).update(last_mobile_access=None)
        me = self.request_session(token)
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["user"], response.data["user"])
        self.profile.refresh_from_db()
        self.assertIsNotNone(self.profile.last_mobile_access)
        result = self.request_session(token, "home/")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data["data"], home.return_value)
        home.assert_called_once_with()

    def test_hashes_and_expiration(self):
        device = token_hex(16)
        before = timezone.now()
        token = self.issue(device_id=device)
        session = MobileSession.objects.get()
        self.assertEqual(session.token_hash, mobile_digest("token", token))
        self.assertEqual(session.device_hash, mobile_digest("device", device))
        self.assertNotIn(token, vars(session).values())
        self.assertNotIn(device, vars(session).values())
        self.assertGreaterEqual(session.expires_at, before + SESSION_LIFETIME)
        self.assertLessEqual(session.expires_at, timezone.now() + SESSION_LIFETIME)
        session.expires_at = timezone.now()
        session.save(update_fields=["expires_at"])
        self.assert_error(self.request_session(token), 401, "invalid_session")

    def test_rotation_and_logout_are_per_device(self):
        old = self.issue(device_id="installation-1")
        other = self.issue(device_id="installation-2")
        new = self.issue(device_id="installation-1")
        self.assert_error(self.request_session(old), 401, "invalid_session")
        result = self.request_session(new, "auth/logout/")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data["status"], "success")
        self.assert_error(self.request_session(new), 401, "invalid_session")
        self.assertEqual(self.request_session(other).status_code, 200)
        self.assertEqual(MobileSession.objects.filter(revoked_at__isnull=True).count(), 1)

    def test_legacy_clients_create_independent_sessions(self):
        first = self.issue()
        second = self.issue()
        self.assertTrue(first != second)
        for token in (first, second):
            self.assertEqual(self.request_session(token).status_code, 200)
        session = MobileSession.objects.get(token_hash=mobile_digest("token", first))
        self.assertIsNone(session.revoked_at)
        self.assertEqual(self.request_session(first, "auth/logout/").status_code, 200)
        session.refresh_from_db()
        self.assertIsNotNone(session.revoked_at)
        self.assert_error(self.request_session(first), 401, "invalid_session")
        self.assert_error(self.request_session(first, "auth/logout/"), 401, "invalid_session")
        self.assertEqual(MobileSession.objects.filter(revoked_at__isnull=True).count(), 1)
        self.assertEqual(self.request_session(second).status_code, 200)

    def test_web_session_and_integration_token_are_isolated(self):
        integration = Token.objects.create(user=self.user)
        self.client.force_login(self.user)
        web_key = self.client.session.session_key
        for path in ("auth/me/", "home/", "auth/logout/"):
            method = self.client.post if path == "auth/logout/" else self.client.get
            self.assert_error(method(BASE + path), 401, "invalid_session")
            self.assert_error(self.request_session(integration.key, path), 401, "invalid_session")
        mobile = self.issue()
        self.assertFalse(Token.objects.filter(key=mobile).exists())
        self.assertEqual(self.request_session(mobile, "auth/logout/").status_code, 200)
        self.assertTrue(Token.objects.filter(pk=integration.pk, user=self.user).exists())
        self.assertEqual(self.client.session.session_key, web_key)
        self.assertEqual(self.client.session["_auth_user_id"], str(self.user.pk))

    def test_mobile_login_does_not_change_web_lock_or_last_login(self):
        until = timezone.now() + timedelta(minutes=10)
        security = LoginSecurity.objects.create(
            user=self.user, failed_attempts=3, locked_until=until
        )
        self.assert_error(self.login(password=token_hex(12)), 401, "invalid_credentials")
        self.issue()
        security.refresh_from_db()
        self.user.refresh_from_db()
        self.assertEqual(security.failed_attempts, 3)
        self.assertEqual(security.locked_until, until)
        self.assertIsNone(self.user.last_login)
        self.assertFalse(Token.objects.filter(user=self.user).exists())

    def test_mobile_limit_includes_unknown_accounts(self):
        for username in (self.user.username, "unknown-mobile-test"):
            for _ in range(ACCOUNT_LIMIT):
                self.assert_error(
                    self.login(username=username, password=token_hex(16)),
                    401, "invalid_credentials",
                )
            limited = self.login(username=username)
            self.assert_error(limited, 429, "too_many_attempts")
            self.assertGreater(int(limited["Retry-After"]), 0)
        self.assertFalse(LoginSecurity.objects.filter(user=self.user).exists())
        self.assertFalse(MobileSession.objects.exists())

    def test_no_implicit_profile_or_access_in_any_registration_mode(self):
        self.profile.delete()
        for mode in MobileAccessSettings.AccessMode.values:
            self.config.access_mode = mode
            self.config.save()
            self.assert_error(self.login(), 403, "access_denied")
        self.assertFalse(MobileUserProfile.objects.exists())
        self.assertFalse(MobileSession.objects.exists())

    def test_non_approved_profiles_and_missing_confirmation(self):
        for status in ("PENDING", "REJECTED", "BLOCKED"):
            self.profile.approval_status = status
            self.profile.save(update_fields=["approval_status"])
            self.assert_error(self.login(), 403, "access_denied")
        self.profile.approval_status = "APPROVED"
        self.profile.email_verified_at = None
        self.profile.save()
        self.assert_error(self.login(), 403, "access_denied")
        self.assertFalse(MobileSession.objects.exists())

    def test_missing_group_even_for_superuser(self):
        self.user.is_superuser = True
        self.user.save(update_fields=["is_superuser"])
        self.user.groups.clear()
        self.assert_error(self.login(), 403, "access_denied")
        self.assertFalse(self.user.groups.exists())

    @patch("api.mobile.views.get_home_data")
    def test_loss_of_group_revokes_all_sessions_before_returning_data(self, home):
        first, second = self.issue(), self.issue()
        self.user.groups.remove(self.group)
        self.assert_error(self.request_session(first, "home/"), 403, "access_denied")
        home.assert_not_called()
        self.user.groups.add(self.group)
        self.assert_error(self.request_session(second), 401, "invalid_session")
        self.assertFalse(MobileSession.objects.filter(revoked_at__isnull=True).exists())

    def test_block_then_approval_does_not_restore_session(self):
        token = self.issue()
        for status in ("BLOCKED", "APPROVED"):
            self.profile.approval_status = status
            self.profile.save(update_fields=["approval_status"])
        self.assert_error(self.request_session(token), 401, "invalid_session")

    def test_deactivation_detected_on_next_request(self):
        token = self.issue()
        other = self.issue()
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        self.assert_error(self.request_session(token), 401, "invalid_session")
        self.assert_error(self.login(), 401, "invalid_credentials")
        self.user.is_active = True
        self.user.save(update_fields=["is_active"])
        self.assert_error(self.request_session(other), 401, "invalid_session")

    def test_loss_of_confirmation_detected_after_bulk_update(self):
        token = self.issue()
        MobileUserProfile.objects.filter(pk=self.profile.pk).update(email_verified_at=None)
        self.assert_error(self.request_session(token), 403, "access_denied")
        self.assertFalse(MobileSession.objects.filter(revoked_at__isnull=True).exists())

    def test_email_change_requires_new_confirmation(self):
        token = self.issue()
        self.user.email = "changed@example.invalid"
        self.user.save(update_fields=["email"])
        self.assert_error(self.request_session(token), 403, "access_denied")
        self.assert_error(self.login(), 403, "access_denied")
        self.profile.email_verified_at = timezone.now()
        self.profile.save(update_fields=["email_verified_at"])
        self.issue()
        self.assert_error(self.request_session(token), 401, "invalid_session")

    def test_password_change_revokes_only_previous_credentials(self):
        token = self.issue()
        self.password = token_hex(24)
        self.user.set_password(self.password)
        self.user.save(update_fields=["password"])
        new = self.issue()
        self.assert_error(self.request_session(token), 401, "invalid_session")
        self.assertEqual(self.request_session(new).status_code, 200)

    def test_maintenance_allows_health_and_logout_only(self):
        token = self.issue()
        self.config.maintenance_mode = True
        self.config.save()
        self.assertEqual(self.client.get(BASE + "health/").status_code, 200)
        self.assert_error(self.login(), 503, "maintenance")
        self.assert_error(self.request_session(token), 503, "maintenance")
        self.assert_error(self.request_session(token, "home/"), 503, "maintenance")
        self.assertEqual(self.request_session(token, "auth/logout/").status_code, 200)

    def test_registration_flags_do_not_block_existing_approved_user(self):
        self.config.access_mode = "RESTRICTED"
        self.config.registration_enabled = False
        self.config.biometric_enabled = False
        self.config.save()
        self.issue()

    def test_missing_or_invalid_settings_fail_closed(self):
        token = self.issue()
        self.config.access_mode = "UNKNOWN"
        self.config.save()
        self.assert_error(self.login(), 503, "access_unavailable")
        self.config.delete()
        self.assert_error(self.request_session(token), 503, "access_unavailable")
        self.assert_error(self.login(), 503, "access_unavailable")
        self.assertFalse(MobileAccessSettings.objects.exists())

    def test_invalid_input_headers_and_methods(self):
        response = self.login(device_id="x" * 129)
        self.assert_error(response, 400, "invalid_request")
        self.assertIn("device_id", response.data["errors"])
        self.assertNotIn(self.password, str(response.data))
        response = self.client.post(BASE + "auth/login/", "{", content_type="application/json")
        self.assert_error(response, 400, "invalid_request")
        for header in ("Token", "Token a b", "Bearer invalid", "Token " + token_hex(32)):
            response = self.client.get(BASE + "auth/me/", HTTP_AUTHORIZATION=header)
            self.assert_error(response, 401, "invalid_session")
        self.assert_error(self.client.get(BASE + "auth/login/"), 405, "method_not_allowed")

    @patch("api.mobile.views.get_home_data", side_effect=RuntimeError("test-only"))
    def test_internal_error_does_not_disclose_details(self, home):
        token = self.issue()
        with self.assertLogs("api.mobile.errors", level="ERROR") as logs:
            response = self.request_session(token, "home/")
        self.assert_error(response, 500, "internal_error")
        home.assert_called_once_with()
        for value in ("test-only", token, self.user.email):
            self.assertNotIn(value, str(response.data))
            self.assertNotIn(value, str(logs.output))
