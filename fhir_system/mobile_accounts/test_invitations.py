from unittest.mock import patch

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.hashers import is_password_usable
from django.contrib.auth.models import Permission
from django.core import mail
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from api.mobile.test_accounts import (
    EMAIL, LOGIN, REQUEST, RESET, VERIFY, last_token, reset_data, strong_password,
)
from .administration import apply_profile_action, provision_mobile_user
from .models import MobileAccessSettings, MobileAdminEvent, MobileChallenge, MobileUserProfile, ProfileOperation
from .services import ACCESS_GROUP


User = get_user_model()


class InvitationTests(TestCase):
    def setUp(self):
        self.config = MobileAccessSettings.objects.create(access_mode="RESTRICTED", registration_enabled=False)
        self.actor = User.objects.create_user(username="operator", is_staff=True)
        self.grant("view_mobileuserprofile", "add_mobileuserprofile")
        self.client.force_login(self.actor)
        self.api = APIClient()
        self.add = reverse("admin:mobile_accounts_mobileuserprofile_add")
        self.listing = reverse("admin:mobile_accounts_mobileuserprofile_changelist")
        self.data = dict(full_name="Pessoa Fictícia", email=EMAIL.upper(), phone="+12025550143",
                         reason="Convite de teste")

    def grant(self, *codes):
        for code in codes:
            self.actor.user_permissions.add(Permission.objects.get(
                content_type__app_label="mobile_accounts", codename=code,
            ))
        self.actor = User.objects.get(pk=self.actor.pk)

    def invite(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(self.add, self.data)
        self.assertRedirects(response, self.listing, fetch_redirect_response=False)
        return MobileUserProfile.objects.get()

    def approve(self):
        self.grant(ProfileOperation.APPROVE.permission)
        apply_profile_action(self.actor, MobileUserProfile.objects.all(), ProfileOperation.APPROVE, "Revisão")

    def post(self, path, **data):
        with self.captureOnCommitCallbacks(execute=True):
            return self.api.post(path, data, format="json").status_code

    def test_restricted_invitation_requires_confirmation_approval_and_password(self):
        self.assertContains(self.client.get(self.listing), "Adicionar usuário")
        self.assertContains(self.client.get(self.add), "Criar e enviar convite")
        profile = self.invite()
        user = profile.user
        self.assertTrue(profile.mobile_only and profile.identity_valid)
        self.assertFalse(profile.email_verified or profile.is_approved or profile.public_signup)
        self.assertFalse(user.groups.exists() or user.user_permissions.exists())
        self.assertFalse(is_password_usable(profile.mobile_password_hash))
        self.assertFalse(profile.terms_accepted_at or profile.privacy_acknowledged_at)
        self.assertFalse(profile.email_marketing_opt_in or profile.whatsapp_marketing_opt_in)
        event = MobileAdminEvent.objects.get(operation=MobileAdminEvent.PROVISION)
        self.assertEqual((event.actor, event.affected_user, event.reason), (self.actor, user, self.data["reason"]))
        self.assertTrue(event.created_at)
        self.assertEqual(mail.outbox[0].to, [EMAIL])
        self.assertIn("Esqueci minha senha", mail.outbox[0].body)
        self.assertEqual(self.post(VERIFY, email=EMAIL, token=last_token()), 200)
        profile.refresh_from_db()
        self.assertTrue(profile.email_verified)
        self.assertFalse(profile.is_approved or user.groups.exists())
        self.assertEqual(self.post(REQUEST, email=EMAIL), 202)
        self.assertEqual(len(mail.outbox), 1)
        self.approve()
        self.assertFalse(user.groups.get(name=ACCESS_GROUP).permissions.exists())
        self.assertEqual(self.post(REQUEST, email=EMAIL), 202)
        self.assertEqual(len(mail.outbox), 2)
        password = strong_password()
        self.assertEqual(self.post(RESET, **reset_data(last_token(), password)), 200)
        self.assertEqual(self.post(LOGIN, username=EMAIL, password=password), 200)
        user.refresh_from_db()
        self.assertFalse(user.is_active or user.is_staff or user.is_superuser or user.has_usable_password())
        self.assertIsNone(authenticate(username=user.username, password=password))
        self.assertIsNone(authenticate(username=EMAIL, password=password))
        self.assertFalse(list(PasswordResetForm().get_users(EMAIL)))
        integration = Token.objects.create(user=user)
        response = self.api.get("/api/integracoes/condicoes-saude/", HTTP_AUTHORIZATION="Token " + integration.key)
        self.assertEqual(response.status_code, 401)
        self.config.refresh_from_db()
        self.assertFalse(self.config.registration_enabled)
        self.assertEqual(self.config.access_mode, "RESTRICTED")

    def test_approval_first_never_verifies_email(self):
        profile = self.invite()
        self.approve()
        profile.refresh_from_db()
        self.assertFalse(profile.email_verified or profile.user.groups.exists())
        self.assertEqual(self.post(VERIFY, email=EMAIL, token=last_token()), 200)
        self.assertTrue(profile.user.groups.filter(name=ACCESS_GROUP).exists())

    def test_no_public_autoapproval_for_invites(self):
        self.config.access_mode = "PUBLIC"
        self.config.registration_enabled = True
        self.config.save()
        profile = self.invite()
        self.assertEqual(self.post(VERIFY, email=EMAIL, token=last_token()), 200)
        profile.refresh_from_db()
        self.assertFalse(profile.is_approved)

    def test_permission_and_csrf(self):
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.actor)
        self.assertEqual(csrf.post(self.add, self.data).status_code, 403)
        self.actor.user_permissions.remove(Permission.objects.get(codename="add_mobileuserprofile"))
        self.assertNotContains(self.client.get(self.listing), "Adicionar usuário")
        self.assertEqual(self.client.post(self.add, self.data).status_code, 403)
        self.assertEqual(self.client.get(self.add).status_code, 403)
        with self.assertRaises(PermissionDenied):
            provision_mobile_user(self.actor, **self.data)
        self.assertFalse(MobileUserProfile.objects.exists())

    def test_add_alone_cannot_provision_or_approve(self):
        self.actor.user_permissions.remove(Permission.objects.get(codename="view_mobileuserprofile"))
        self.assertEqual(self.client.post(self.add, self.data).status_code, 403)
        self.grant("view_mobileuserprofile")
        profile = self.invite()
        with self.assertRaises(PermissionDenied):
            apply_profile_action(self.actor, MobileUserProfile.objects.all(), ProfileOperation.APPROVE, "Revisão")
        profile.refresh_from_db()
        self.assertFalse(profile.is_approved)

    def test_duplicates_and_web_collision(self):
        web = User.objects.create_user(username="web", email="web@example.invalid")
        self.invite()
        for changes in ({"email": web.email, "phone": "+12025550144"},
                        {"phone": "+12025550145"}, {"email": "other@example.invalid"}):
            self.assertContains(self.client.post(self.add, {**self.data, **changes}), "Já existe")
        self.assertEqual(MobileUserProfile.objects.count(), 1)
        self.assertFalse(MobileUserProfile.objects.filter(user=web).exists())
        self.assertEqual(MobileAdminEvent.objects.count(), 1)

    def test_reason_and_maintenance(self):
        with self.assertRaises(ValidationError):
            provision_mobile_user(self.actor, **{**self.data, "reason": " "})
        self.config.maintenance_mode = True
        self.config.save()
        self.assertContains(self.client.post(self.add, self.data), "manutenção")
        self.assertFalse(MobileUserProfile.objects.exists())

    def test_audit_failure_rolls_back_user_profile_and_mail(self):
        with self.captureOnCommitCallbacks(execute=True):
            with patch.object(MobileAdminEvent.objects, "create", side_effect=RuntimeError):
                with self.assertRaises(RuntimeError):
                    provision_mobile_user(self.actor, **self.data)
        self.assertFalse(User.objects.filter(email=EMAIL).exists())
        self.assertFalse(MobileUserProfile.objects.exists() or MobileChallenge.objects.exists())
        self.assertFalse(mail.outbox)
