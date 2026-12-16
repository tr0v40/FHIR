from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from secrets import choice, token_hex
from threading import Barrier

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.models import Group, Permission
from django.core import mail
from django.db import connections
from django.test import skipUnlessDBFeature
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient, APITestCase, APITransactionTestCase

from mobile_accounts.administration import apply_profile_action
from mobile_accounts.exports import export_profiles
from mobile_accounts.models import (
    MobileAccessSettings, MobileAdminEvent, MobileChallenge, MobileSession,
    MobileUserProfile, ProfileOperation,
)
from mobile_accounts.services import ACCESS_GROUP


User = get_user_model()
EMAIL = "sample@example.invalid"
BASE = "/api/mobile/v1/auth/"
REGISTER = BASE + "register/"
VERIFY = BASE + "email/confirm/"
RESEND = BASE + "email/resend/"
REQUEST = BASE + "password/reset/request/"
RESET = BASE + "password/reset/confirm/"
LOGIN = BASE + "login/"
ME = BASE + "me/"


def strong_password():
    # Evita o alfabeto hexadecimal do username gerado no cadastro.
    return "G7!" + "".join(choice("ghijklmnopqrstuvwxyzGHIJKLMNOPQRSTUVWXYZ") for _ in range(24))


def signup_data(password):
    return {
        "full_name": "Pessoa Fictícia",
        "email": EMAIL, "phone": "+12025550141",
        "password": password, "password_confirm": password,
        "terms_accepted": True, "terms_version": "1.0",
        "privacy_acknowledged": True, "privacy_version": "2026-01",
    }


def last_token():
    return mail.outbox[-1].body.splitlines()[2]


def reset_data(token, password):
    return {
        "email": EMAIL, "token": token, "new_password": password, "new_password_confirm": password,
    }


class MobileAccountTests(APITestCase):
    def setUp(self):
        self.password = strong_password()
        self.config = MobileAccessSettings.objects.create(access_mode="PUBLIC")

    def post(self, url, data):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(url, data, format="json")

    def register(self, **changes):
        return self.post(REGISTER, {**signup_data(self.password), **changes})

    def confirm(self, token):
        return self.post(VERIFY, {"email": EMAIL, "token": token})

    def login(self, password=None):
        return self.post(LOGIN, {"username": EMAIL.upper(), "password": password or self.password})

    def profile(self):
        return MobileUserProfile.objects.select_related("user").get(mobile_email=EMAIL)

    def confirmed(self):
        self.assertEqual(self.register().status_code, 202)
        self.assertEqual(self.confirm(last_token()).status_code, 200)
        return self.profile()

    def action(self, operation):
        actor, _ = User.objects.get_or_create(
            username="test-operator", defaults={"is_staff": True, "is_superuser": True},
        )
        apply_profile_action(actor, MobileUserProfile.objects.all(), operation, "Teste administrativo")

    def test_signup_normalizes_and_records_consent_without_credentials_in_response(self):
        response = self.register(email="  " + EMAIL.upper() + " ", whatsapp_marketing_opt_in=True)
        self.assertEqual(response.status_code, 202)
        self.assertEqual(set(response.data), {"status", "message"})
        profile = self.profile()
        self.assertEqual(profile.user.email, EMAIL)
        self.assertEqual(profile.user.get_full_name(), "Pessoa Fictícia")
        self.assertEqual(profile.terms_version, "1.0")
        self.assertEqual(profile.privacy_version, "2026-01")
        self.assertIsNotNone(profile.terms_accepted_at)
        self.assertIsNotNone(profile.privacy_acknowledged_at)
        self.assertFalse(profile.email_marketing_opt_in)
        self.assertTrue(profile.whatsapp_marketing_opt_in)
        self.assertIsNotNone(profile.whatsapp_opt_in_updated_at)
        self.assertFalse(profile.is_approved or profile.email_verified)
        self.assertFalse(profile.user.groups.exists())
        self.assertEqual(mail.outbox[0].to, [EMAIL])
        self.assertFalse(last_token() in str(response.data))
        self.assertFalse(last_token() == MobileChallenge.objects.get().token_hash)
        self.assertFalse(profile.mobile_password_hash == self.password)
        self.assertEqual(self.login().status_code, 403)

    def test_input_validation_and_no_unrequested_data(self):
        for invalid in (
            {"phone": "1234"}, {"email": "invalid"}, {"terms_accepted": False},
            {"privacy_acknowledged": False}, {"terms_version": " "}, {"privacy_version": ""},
            {"email_marketing_opt_in": "true"}, {"password_confirm": token_hex(8)},
            {"full_name": " "}, {"cpf": "invalid"}, {"is_staff": True},
        ):
            self.assertEqual(self.register(**invalid).status_code, 400)
        self.assertFalse(User.objects.exists())
        self.assertFalse(mail.outbox)

    def test_password_validators_for_registration_and_reset(self):
        numeric = "1" * 12
        self.assertEqual(self.register(password=numeric, password_confirm=numeric).status_code, 400)
        self.confirmed()
        self.post(REQUEST, {"email": EMAIL})
        token = last_token()
        self.assertEqual(self.post(RESET, reset_data(token, numeric)).status_code, 400)
        self.assertEqual(self.post(RESET, reset_data(token, strong_password())).status_code, 200)

    def test_restricted_and_disabled_registration(self):
        self.config.access_mode = "RESTRICTED"
        self.config.save()
        self.assertEqual(self.register().status_code, 403)
        self.config.access_mode = "PUBLIC"
        self.config.registration_enabled = False
        self.config.save()
        self.assertEqual(self.register().status_code, 403)
        self.assertFalse(MobileUserProfile.objects.exists())

    def test_maintenance_and_missing_settings_block_all_flows(self):
        self.config.maintenance_mode = True
        self.config.save()
        for url, data in (
            (REGISTER, signup_data(self.password)), (VERIFY, {"email": EMAIL, "token": token_hex(32)}),
            (RESEND, {"email": EMAIL}), (REQUEST, {"email": EMAIL}),
            (RESET, reset_data(token_hex(32), strong_password())),
        ):
            self.assertEqual(self.post(url, data).status_code, 503)
        self.config.delete()
        self.assertEqual(self.register().status_code, 503)
        self.assertFalse(mail.outbox)

    def test_public_confirmation_grants_only_access_group(self):
        profile = self.confirmed()
        self.assertTrue(profile.is_approved and profile.email_verified)
        self.assertIsNotNone(profile.approved_at)
        self.assertIsNone(profile.approved_by)
        self.assertEqual(list(profile.user.groups.values_list("name", flat=True)), [ACCESS_GROUP])
        self.assertEqual(MobileAdminEvent.objects.get().operation, "approve")
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["user"]["username"], EMAIL)
        me = self.client.get(ME, HTTP_AUTHORIZATION="Token " + response.data["token"])
        self.assertEqual(me.status_code, 200)

    def test_confirmation_before_admin_approval(self):
        self.config.access_mode = "APPROVAL_REQUIRED"
        self.config.save()
        profile = self.confirmed()
        self.assertFalse(profile.is_approved)
        self.assertFalse(profile.user.groups.exists())
        self.assertEqual(self.login().status_code, 403)
        self.action(ProfileOperation.APPROVE)
        self.assertEqual(self.login().status_code, 200)

    def test_approval_before_confirmation_does_not_enable_access(self):
        self.config.access_mode = "APPROVAL_REQUIRED"
        self.config.save()
        self.register()
        self.action(ProfileOperation.APPROVE)
        profile = self.profile()
        self.assertFalse(profile.email_verified or profile.user.groups.exists())
        self.assertEqual(self.login().status_code, 403)
        self.assertEqual(self.confirm(last_token()).status_code, 200)
        self.assertEqual(self.login().status_code, 200)

    def test_policy_change_cannot_promote_pending_user(self):
        self.config.access_mode = "APPROVAL_REQUIRED"
        self.config.save()
        self.register()
        self.config.access_mode = "PUBLIC"
        self.config.save()
        self.assertEqual(self.confirm(last_token()).status_code, 200)
        self.assertFalse(self.profile().is_approved)

    def test_privileged_group_is_never_assigned(self):
        group, _ = Group.objects.get_or_create(name=ACCESS_GROUP)
        group.permissions.add(Permission.objects.get(codename="change_mobileaccesssettings"))
        self.register()
        self.assertEqual(self.confirm(last_token()).status_code, 503)
        profile = self.profile()
        self.assertFalse(profile.email_verified or profile.user.groups.exists())

    def test_legacy_email_or_username_cannot_be_claimed_or_reset(self):
        existing = User.objects.create_user(
            username="legacy", email=EMAIL.upper(), password=self.password
        )
        integration = Token.objects.create(user=existing)
        original = existing.password
        expected = self.register()
        self.assertEqual(expected.status_code, 202)
        self.assertEqual(self.post(REQUEST, {"email": EMAIL}).data, expected.data)
        self.assertEqual(self.post(RESEND, {"email": EMAIL}).data, expected.data)
        existing.refresh_from_db()
        self.assertTrue(existing.password == original)
        self.assertTrue(Token.objects.filter(pk=integration.pk).exists())
        self.assertFalse(existing.groups.exists())
        User.objects.create_user(username="other@example.invalid")
        self.assertEqual(self.register(email="other@example.invalid").data, expected.data)
        self.assertFalse(MobileUserProfile.objects.exists())
        self.assertFalse(mail.outbox)

    def test_duplicate_email_and_phone_do_not_replace_signup(self):
        first = self.register()
        duplicate = self.register(email=EMAIL.upper(), phone="+12025550142")
        same_phone = self.register(email="other@example.invalid")
        for item in (duplicate, same_phone):
            self.assertEqual((item.status_code, item.data), (first.status_code, first.data))
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(MobileUserProfile.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_mobile_account_cannot_login_or_reset_on_web_or_integration(self):
        profile = self.confirmed()
        user = profile.user
        self.assertFalse(user.is_active or user.is_staff or user.is_superuser)
        self.assertFalse(user.has_usable_password() or user.user_permissions.exists())
        for username in (user.username, EMAIL):
            self.assertIsNone(authenticate(username=username, password=self.password))
        self.assertFalse(list(PasswordResetForm().get_users(EMAIL)))
        token = Token.objects.create(user=user)
        response = self.client.get(
            "/api/integracoes/condicoes-saude/", HTTP_AUTHORIZATION="Token " + token.key
        )
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        self.assertEqual(self.login().status_code, 200)

    def test_incompatible_django_identity_revokes_access(self):
        profile = self.confirmed()
        token = self.login().data["token"]
        User.objects.filter(pk=profile.user_id).update(is_active=True)
        self.assertEqual(self.client.get(ME, HTTP_AUTHORIZATION="Token " + token).status_code, 401)
        self.assertEqual(self.login().status_code, 401)
        self.assertFalse(MobileSession.objects.filter(revoked_at__isnull=True).exists())

    def test_resend_rotates_token_and_confirmation_is_single_use(self):
        self.register()
        original = last_token()
        self.assertEqual(self.post(RESEND, {"email": EMAIL}).status_code, 202)
        replacement = last_token()
        self.assertFalse(original == replacement)
        self.assertEqual(self.confirm(original).status_code, 400)
        self.assertEqual(self.confirm(replacement).status_code, 200)
        self.assertEqual(self.confirm(replacement).status_code, 400)
        self.assertFalse(MobileChallenge.objects.exists())

    def test_address_change_invalidates_confirmation(self):
        self.register()
        User.objects.update(email="changed@example.invalid")
        self.assertEqual(self.confirm(last_token()).status_code, 400)
        self.assertFalse(self.profile().email_verified)

    def test_expired_challenges_and_failed_attempts(self):
        self.register()
        MobileChallenge.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.confirm(last_token()).status_code, 400)
        self.post(RESEND, {"email": EMAIL})
        token = last_token()
        for _ in range(5):
            self.assertEqual(self.confirm(token_hex(32)).status_code, 400)
        self.assertEqual(self.confirm(token).status_code, 400)
        self.assertFalse(MobileChallenge.objects.exists())

    def test_limits_apply_to_unknown_addresses_too(self):
        for url in (RESEND, REQUEST):
            for _ in range(3):
                self.assertEqual(self.post(url, {"email": EMAIL}).status_code, 202)
            limited = self.post(url, {"email": EMAIL})
            self.assertEqual(limited.status_code, 429)
            self.assertIn("Retry-After", limited)
        self.assertFalse(mail.outbox)

    def test_registration_is_rate_limited(self):
        for _ in range(3):
            self.assertEqual(self.register().status_code, 202)
        self.assertEqual(self.register().status_code, 429)
        self.assertEqual(len(mail.outbox), 1)

    def test_reset_requires_verified_eligible_account_and_is_non_enumerating(self):
        unknown = self.post(REQUEST, {"email": EMAIL})
        self.register()
        unverified = self.post(REQUEST, {"email": EMAIL})
        self.assertEqual(len(mail.outbox), 1)
        self.confirm(last_token())
        valid = self.post(REQUEST, {"email": EMAIL})
        self.assertEqual(len(mail.outbox), 2)
        for response in (unknown, unverified):
            self.assertEqual((response.status_code, response.data), (valid.status_code, valid.data))

    def test_reset_revokes_all_sessions_preserves_user_and_drf_token(self):
        profile = self.confirmed()
        original = profile.user.password
        integration = Token.objects.create(user=profile.user)
        sessions = [self.login().data["token"] for _ in range(2)]
        self.post(REQUEST, {"email": EMAIL})
        token = last_token()
        password = strong_password()
        self.assertEqual(self.post(RESET, reset_data(token, password)).status_code, 200)
        self.assertEqual(self.post(RESET, reset_data(token, password)).status_code, 400)
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.login(password).status_code, 200)
        for item in sessions:
            self.assertEqual(self.client.get(ME, HTTP_AUTHORIZATION="Token " + item).status_code, 401)
        profile.user.refresh_from_db()
        self.assertTrue(profile.user.password == original)
        self.assertTrue(Token.objects.filter(pk=integration.pk).exists())

    def test_reset_rotation_expiry_and_purpose_separation(self):
        self.confirmed()
        self.post(REQUEST, {"email": EMAIL})
        first = last_token()
        self.post(REQUEST, {"email": EMAIL})
        second = last_token()
        self.assertEqual(self.confirm(second).status_code, 400)
        self.assertEqual(self.post(RESET, reset_data(first, strong_password())).status_code, 400)
        MobileChallenge.objects.update(expires_at=timezone.now())
        self.assertEqual(self.post(RESET, reset_data(second, strong_password())).status_code, 400)

    def test_admin_block_invalidates_recovery_and_reactivation_requires_login(self):
        profile = self.confirmed()
        session = self.login().data["token"]
        self.post(REQUEST, {"email": EMAIL})
        token = last_token()
        self.action(ProfileOperation.BLOCK)
        self.assertFalse(profile.user.groups.exists())
        self.assertFalse(MobileChallenge.objects.exists())
        self.action(ProfileOperation.REACTIVATE)
        self.assertEqual(self.post(RESET, reset_data(token, strong_password())).status_code, 400)
        self.assertEqual(self.client.get(ME, HTTP_AUTHORIZATION="Token " + session).status_code, 401)
        self.assertEqual(self.login().status_code, 200)

    def test_rejection_invalidates_verification_and_denies_resend(self):
        self.register()
        token = last_token()
        self.action(ProfileOperation.REJECT)
        self.assertEqual(self.confirm(token).status_code, 400)
        self.assertEqual(self.post(RESEND, {"email": EMAIL}).status_code, 202)
        self.assertEqual(len(mail.outbox), 1)
        self.assertFalse(self.profile().user.groups.exists())

    def test_changed_email_cannot_redeem_old_reset_token(self):
        profile = self.confirmed()
        self.post(REQUEST, {"email": EMAIL})
        User.objects.filter(pk=profile.user_id).update(email="changed@example.invalid")
        response = self.post(RESET, reset_data(last_token(), strong_password()))
        self.assertEqual(response.status_code, 400)
        self.assertTrue(self.profile().mobile_password_hash == profile.mobile_password_hash)

    def test_confirmed_legacy_mobile_profile_cannot_reset_web_password(self):
        user = User.objects.create_user(username="old-account", email=EMAIL, password=self.password)
        group, _ = Group.objects.get_or_create(name=ACCESS_GROUP)
        user.groups.add(group)
        MobileUserProfile.objects.create(
            user=user, phone="+12025550143", approval_status="APPROVED",
            email_verified_at=timezone.now(),
        )
        legacy = self.post(LOGIN, {"username": user.username, "password": self.password})
        self.assertEqual(legacy.status_code, 200)
        self.assertEqual(self.post(REQUEST, {"email": EMAIL}).status_code, 202)
        self.assertFalse(mail.outbox)
        self.assertFalse(MobileChallenge.objects.exists())
        self.assertTrue(user.check_password(self.password))
        self.assertIsNotNone(authenticate(username=user.username, password=self.password))

    def test_new_account_exports_respect_each_consent(self):
        self.register(email_marketing_opt_in=True)
        self.confirm(last_token())
        actor = User.objects.create_superuser(
            username="test-export", email="export@example.invalid", password=token_hex(24),
        )
        profiles = MobileUserProfile.objects.all()
        emails = export_profiles(actor, profiles, ProfileOperation.EMAIL, "Teste de consentimento")
        phones = export_profiles(actor, profiles, ProfileOperation.WHATSAPP, "Teste de consentimento")
        self.assertIn(EMAIL, emails.content.decode("utf-8-sig"))
        self.assertNotIn(self.profile().phone, phones.content.decode("utf-8-sig"))

    def test_pending_public_registration_respects_tightened_policy(self):
        self.register()
        self.config.access_mode = "APPROVAL_REQUIRED"
        self.config.save()
        self.assertEqual(self.confirm(last_token()).status_code, 200)
        self.assertFalse(self.profile().is_approved)
        self.assertEqual(self.login().status_code, 403)


@skipUnlessDBFeature("has_select_for_update", "has_select_for_update_of")
class ConcurrentAccountsTests(APITransactionTestCase):
    def setUp(self):
        self.password = strong_password()
        MobileAccessSettings.objects.create(access_mode="PUBLIC")

    def race(self, url, data):
        start = Barrier(2, timeout=15)

        def submit():
            try:
                start.wait()
                return APIClient().post(url, data, format="json").status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(submit) for _ in range(2)]
            return sorted(job.result(timeout=45) for job in jobs)

    def test_parallel_signup_has_one_identity_and_one_token(self):
        self.assertEqual(self.race(REGISTER, signup_data(self.password)), [202, 202])
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(MobileUserProfile.objects.count(), 1)
        self.assertEqual(MobileChallenge.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_concurrent_reset_redeems_once(self):
        self.client.post(REGISTER, signup_data(self.password), format="json")
        self.client.post(VERIFY, {"email": EMAIL, "token": last_token()}, format="json")
        self.client.post(REQUEST, {"email": EMAIL}, format="json")
        self.assertEqual(self.race(RESET, reset_data(last_token(), strong_password())), [200, 400])
        self.assertFalse(MobileChallenge.objects.exists())
