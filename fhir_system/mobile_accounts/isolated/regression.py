"""Regressões com dados fictícios, selecionadas exclusivamente pelo lançador."""

from secrets import token_hex

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from core.models import LoginSecurity
from mobile_accounts.administration import apply_profile_action
from mobile_accounts.models import (
    MobileAccessSettings, MobileUserProfile, ProfileOperation,
)
from mobile_accounts.services import ACCESS_GROUP
from .cluster import TEST
from .runtime import current


LOGIN = "/api/mobile/v1/auth/login/"
ME = "/api/mobile/v1/auth/me/"
LOGOUT = "/api/mobile/v1/auth/logout/"
INTEGRATION = "/api/integracoes/condicoes-saude/"


class MobileBoundaryTests(APITestCase):
    def setUp(self):
        if settings.SETTINGS_MODULE == "mobile_accounts.local_tests.config":
            from mobile_accounts.local_tests.scope import validate_django

            self.target = validate_django()
        else:
            self.target = current()
            self.assertEqual(self.target.database, TEST)
        self.assertEqual(connection.settings_dict["NAME"], self.target.database)
        self.password = token_hex(24)
        self.user = get_user_model().objects.create_user(
            username="fictional-mobile-lab", password=self.password, email="lab@example.invalid"
        )
        group, _ = Group.objects.get_or_create(name=ACCESS_GROUP)
        self.user.groups.add(group)
        self.profile = MobileUserProfile.objects.create(
            user=self.user, phone="+12025550172", approval_status="APPROVED",
            email_verified_at=timezone.now(),
        )
        MobileAccessSettings.objects.create()
        self.integration = Token.objects.create(user=self.user)

    def issue(self):
        response = self.client.post(
            LOGIN, {"username": self.user.username, "password": self.password}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        return "Token " + response.data["token"]

    def assert_integration_credential_intact(self):
        # O usuário fictício é autenticado pelo DRF, mas não tem autorização
        # na integração real. Não substituir a lista de acesso nem ler dados clínicos.
        response = self.client.get(INTEGRATION, HTTP_AUTHORIZATION="Token " + self.integration.key)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.wsgi_request.user.pk, self.user.pk)

    def test_schema_migrations_and_single_connection(self):
        self.assertEqual(set(settings.DATABASES), {"default"})
        self.assertFalse(settings.DATABASE_ROUTERS)
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database(), current_schema()")
            self.assertEqual(cursor.fetchone(), (self.target.database, self.target.schema))
        applied = MigrationRecorder(connection).applied_migrations()
        for name in ("0001_initial", "0002_mobile_security", "0003_mobile_administration"):
            self.assertIn(("mobile_accounts", name), applied)

    def test_mobile_token_cannot_authenticate_web_or_integration(self):
        header = self.issue()
        self.assertEqual(self.client.get(ME, HTTP_AUTHORIZATION=header).status_code, 200)
        self.assertEqual(self.client.get(INTEGRATION, HTTP_AUTHORIZATION=header).status_code, 401)
        admin = self.client.get("/admin/", HTTP_AUTHORIZATION=header)
        self.assertEqual(admin.status_code, 302)
        self.assertFalse(admin.wsgi_request.user.is_authenticated)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assert_integration_credential_intact()

    def test_web_login_and_logout_do_not_change_mobile_session(self):
        header = self.issue()
        self.assertTrue(self.client.login(username=self.user.username, password=self.password))
        self.assertEqual(self.client.get(ME).status_code, 401)
        self.assertEqual(self.client.post(LOGOUT).status_code, 401)
        self.client.logout()
        self.assertEqual(self.client.get(ME, HTTP_AUTHORIZATION=header).status_code, 200)
        self.assert_integration_credential_intact()

    def test_web_and_mobile_failure_counters_are_independent(self):
        self.assertFalse(self.client.login(username=self.user.username, password=token_hex(24)))
        for _ in range(5):
            response = self.client.post(
                LOGIN, {"username": self.user.username, "password": token_hex(24)}, format="json"
            )
            self.assertEqual(response.status_code, 401)
        self.assertEqual(LoginSecurity.objects.get(user=self.user).failed_attempts, 1)
        self.assertTrue(self.client.login(username=self.user.username, password=self.password))
        response = self.client.post(
            LOGIN, {"username": self.user.username, "password": self.password}, format="json"
        )
        self.assertEqual(response.status_code, 429)
        self.assertEqual(LoginSecurity.objects.get(user=self.user).failed_attempts, 0)

    def test_admin_block_preserves_live_web_session_and_integration_token(self):
        actor = get_user_model().objects.create_superuser(
            username="fictional-lab-operator", email="operator@example.invalid", password=token_hex(24)
        )
        self.assertTrue(self.client.login(username=self.user.username, password=self.password))
        key = self.client.session.session_key
        header = self.issue()
        apply_profile_action(
            actor, MobileUserProfile.objects.filter(pk=self.profile.pk),
            ProfileOperation.BLOCK, "Verificação de isolamento no laboratório",
        )
        self.assertEqual(self.client.get(ME, HTTP_AUTHORIZATION=header).status_code, 401)
        self.assertEqual(self.client.session.session_key, key)
        self.assertEqual(self.client.session["_auth_user_id"], str(self.user.pk))
        self.assert_integration_credential_intact()
