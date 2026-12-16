import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
from secrets import token_hex
from threading import Barrier
from unittest.mock import patch

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import IntegrityError, connections, transaction
from django.test import RequestFactory, SimpleTestCase, TestCase, TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone
from rest_framework.authtoken.models import Token

from .administration import apply_profile_action, save_settings
from .exports import export_profiles, safe_cell
from .models import (
    MobileAccessSettings, MobileAdminEvent, MobileSession, MobileUserProfile,
    ProfileOperation as Op,
)
from .services import ACCESS_GROUP, MobileAccessError, authenticate_session, login


User = get_user_model()
REASON = "Revisão administrativa de teste"


class MobileAdminTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(username="test-admin", is_staff=True)
        self.client.force_login(self.staff)
        self.password = token_hex(24)
        self.user = User.objects.create_user(
            username="test-mobile", password=self.password,
            email="mobile@example.invalid", first_name="Exemplo",
        )
        self.profile = MobileUserProfile.objects.create(user=self.user, phone="+12025550126")
        self.url = reverse("admin:mobile_accounts_mobileuserprofile_changelist")
        self.selection = MobileUserProfile.objects.filter(pk=self.profile.pk)

    def grant(self, *codes):
        for code in codes:
            permission = Permission.objects.get(
                content_type__app_label="mobile_accounts", codename=code
            )
            self.staff.user_permissions.add(permission)
        self.staff = User.objects.get(pk=self.staff.pk)

    def allow(self, *operations):
        self.grant("view_mobileuserprofile", *(op.permission for op in operations))

    def apply(self, operation, reason=REASON):
        return apply_profile_action(self.staff, self.selection, operation, reason)

    def action(self, operation, query="", across=False, reason=REASON):
        return self.client.post(self.url + query, {
            "action": operation.value, "index": "0", "reason": reason,
            "_selected_action": [str(self.profile.pk)], "select_across": "1" if across else "0",
        })

    def enable_login(self):
        MobileAccessSettings.objects.create()
        group, _ = Group.objects.get_or_create(name=ACCESS_GROUP)
        self.user.groups.add(group)
        self.profile.approval_status = "APPROVED"
        self.profile.email_verified_at = timezone.now()
        self.profile.save()

    def issue(self):
        return login(
            username=self.user.username, password=self.password, remote_addr="192.0.2.5"
        )[1]

    def csv_rows(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("attachment", response["Content-Disposition"])
        return list(csv.reader(StringIO(response.content.decode("utf-8-sig")), delimiter=";"))

    def test_initializer_is_restrictive_and_preserves_existing_row(self):
        call_command("init_mobile_settings", stdout=StringIO())
        config = MobileAccessSettings.objects.get()
        self.assertEqual(config.pk, 1)
        self.assertEqual(config.access_mode, "RESTRICTED")
        self.assertFalse(config.registration_enabled or config.biometric_enabled)
        config.maintenance_mode = True
        config.save()
        call_command("init_mobile_settings", stdout=StringIO())
        self.assertTrue(MobileAccessSettings.objects.get().maintenance_mode)
        self.assertEqual(MobileAdminEvent.objects.get().operation, MobileAdminEvent.INITIALIZE)
        with self.assertRaises(IntegrityError), transaction.atomic():
            MobileAccessSettings.objects.create(pk=2)

    def test_settings_admin_records_actor_reason_and_detects_stale_form(self):
        self.grant("change_mobileaccesssettings")
        config = MobileAccessSettings.objects.create()
        url = reverse("admin:mobile_accounts_mobileaccesssettings_change", args=[config.pk])
        self.assertContains(self.client.get(url), 'name="version"')
        post = {
            "version": config.updated_at.isoformat(), "reason": REASON, "access_mode": "PUBLIC",
            "registration_enabled": "on", "maintenance_mode": "on",
        }
        self.assertEqual(self.client.post(url, post).status_code, 302)
        config.refresh_from_db()
        self.assertEqual(config.updated_by, self.staff)
        self.assertTrue(config.maintenance_mode)
        self.assertFalse(config.biometric_enabled)
        event = MobileAdminEvent.objects.get()
        self.assertEqual(event.actor, self.staff)
        self.assertEqual(event.previous_state["access_mode"], "APPROVAL_REQUIRED")
        self.assertEqual(event.new_state["access_mode"], "PUBLIC")
        self.assertEqual(event.reason, REASON)
        post["access_mode"] = "RESTRICTED"
        self.assertContains(self.client.post(url, post), "Recarregue")
        self.assertEqual(MobileAdminEvent.objects.count(), 1)
        self.assertEqual(MobileAccessSettings.objects.get().access_mode, "PUBLIC")

    def test_settings_viewer_cannot_write_create_or_delete(self):
        self.grant("view_mobileaccesssettings")
        config = MobileAccessSettings.objects.create()
        url = reverse("admin:mobile_accounts_mobileaccesssettings_change", args=[1])
        self.assertNotContains(self.client.get(url), 'name="reason"')
        self.assertEqual(self.client.post(url).status_code, 403)
        with self.assertRaises(PermissionDenied):
            save_settings(self.staff, config, config.updated_at.isoformat(), REASON)
        for suffix, args in (("add", []), ("delete", [1])):
            path = reverse("admin:mobile_accounts_mobileaccesssettings_" + suffix, args=args)
            self.assertEqual(self.client.post(path).status_code, 403)

    def test_approval_does_not_verify_email_join_group_or_elevate_user(self):
        self.allow(Op.APPROVE)
        self.assertEqual(self.action(Op.APPROVE).status_code, 302)
        self.profile.refresh_from_db()
        self.user.refresh_from_db()
        self.assertTrue(self.profile.is_approved)
        self.assertIsNotNone(self.profile.approved_at)
        self.assertEqual(self.profile.approved_by, self.staff)
        self.assertIsNone(self.profile.email_verified_at)
        self.assertFalse(self.profile.verified_email_hash)
        self.assertFalse(self.user.is_staff or self.user.is_superuser)
        self.assertFalse(self.user.groups.exists() or self.user.user_permissions.exists())
        event = MobileAdminEvent.objects.get()
        self.assertEqual(event.affected_user, self.user)
        self.assertEqual(event.actor, self.staff)
        self.assertEqual(event.reason, REASON)
        self.assertEqual(event.previous_state["approval_status"], "PENDING")
        self.assertEqual(event.new_state["approval_status"], "APPROVED")

    def test_rejection_block_and_reactivation_cannot_bypass_approval(self):
        self.allow(Op.REJECT, Op.BLOCK, Op.REACTIVATE, Op.APPROVE)
        self.apply(Op.REJECT)
        self.apply(Op.BLOCK)
        with self.assertRaises(ValidationError):
            self.apply(Op.APPROVE)
        self.apply(Op.REACTIVATE)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.approval_status, "REJECTED")
        self.apply(Op.APPROVE)
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.is_approved)

    def test_legacy_block_requires_review(self):
        self.allow(Op.REACTIVATE)
        self.selection.update(approval_status="BLOCKED")
        self.apply(Op.REACTIVATE)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.approval_status, "PENDING")

    def test_mobile_block_preserves_django_account_and_integration(self):
        self.allow(Op.BLOCK, Op.REACTIVATE)
        self.enable_login()
        integration = Token.objects.create(user=self.user)
        first, second = self.issue(), self.issue()
        self.apply(Op.BLOCK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)
        self.assertTrue(self.user.groups.filter(name=ACCESS_GROUP).exists())
        self.assertTrue(Token.objects.filter(pk=integration.pk, user=self.user).exists())
        self.assertFalse(MobileSession.objects.filter(revoked_at__isnull=True).exists())
        with self.assertRaises(MobileAccessError):
            self.issue()
        self.apply(Op.REACTIVATE)
        for token in (first, second):
            with self.assertRaises(MobileAccessError):
                authenticate_session(token)
        self.issue()

    def test_revoke_without_changing_status_and_count_only_live_sessions(self):
        self.allow(Op.REVOKE)
        self.enable_login()
        self.issue()
        self.issue()
        self.issue()
        sessions = list(MobileSession.objects.order_by("pk"))
        sessions[0].expires_at = timezone.now() - timedelta(minutes=1)
        sessions[0].save(update_fields=["expires_at"])
        sessions[1].revoked_at = timezone.now()
        sessions[1].save(update_fields=["revoked_at"])
        model_admin = admin.site._registry[MobileUserProfile]
        obj = model_admin.get_queryset(RequestFactory().get(self.url)).get()
        self.assertEqual(model_admin.session_count(obj), 1)
        self.apply(Op.REVOKE)
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.is_approved)
        self.assertFalse(MobileSession.objects.filter(revoked_at__isnull=True).exists())
        self.assertEqual(MobileAdminEvent.objects.get().new_state["unrevoked_sessions"], 0)

    def test_permissions_checked_in_menu_and_services(self):
        self.allow(Op.REJECT)
        request = RequestFactory().get(self.url)
        request.user = self.staff
        actions = admin.site._registry[MobileUserProfile].get_actions(request)
        self.assertEqual(set(actions), {Op.REJECT.value})
        with self.assertRaises(PermissionDenied):
            self.apply(Op.APPROVE)
        with self.assertRaises(PermissionDenied):
            export_profiles(self.staff, self.selection, Op.EXPORT, REASON)
        self.action(Op.APPROVE)
        self.assertFalse(MobileAdminEvent.objects.exists())
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.approval_status, "PENDING")

    def test_non_staff_cannot_use_actions_even_with_permissions(self):
        self.allow(Op.APPROVE)
        self.staff.is_staff = False
        with self.assertRaises(PermissionDenied):
            self.apply(Op.APPROVE)

    def test_mandatory_reason_and_atomic_batch(self):
        self.allow(Op.APPROVE)
        with self.assertRaises(ValidationError):
            self.apply(Op.APPROVE, "   ")
        MobileUserProfile.objects.create(
            user=User.objects.create_user(username="test-blocked"), phone="+12025550127",
            approval_status="BLOCKED",
        )
        with self.assertRaises(ValidationError):
            apply_profile_action(self.staff, MobileUserProfile.objects.all(), Op.APPROVE, REASON)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.approval_status, "PENDING")
        self.assertFalse(MobileAdminEvent.objects.exists())

    def test_audit_failure_rolls_back_revocation_and_block(self):
        self.enable_login()
        self.allow(Op.BLOCK)
        token = self.issue()
        with patch.object(MobileAdminEvent.objects, "create", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.apply(Op.BLOCK)
        self.assertEqual(authenticate_session(token)[0], self.user)

    def test_history_is_view_only(self):
        self.allow(Op.APPROVE)
        self.apply(Op.APPROVE)
        event = MobileAdminEvent.objects.get()
        url = reverse("admin:mobile_accounts_mobileadminevent_change", args=[event.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.grant("view_mobileadminevent")
        self.assertContains(self.client.get(url), REASON)
        self.assertEqual(self.client.post(url, {"reason": "alterado"}).status_code, 403)
        self.assertEqual(MobileAdminEvent.objects.get().reason, REASON)

    def test_csv_filters_search_and_no_credentials(self):
        self.allow(Op.EXPORT)
        self.enable_login()
        token = self.issue()
        MobileUserProfile.objects.create(
            user=User.objects.create_user(username="test-other", email="other@example.invalid"),
            phone="+12025550129",
        )
        self.user.first_name = "=1+1"
        self.user.save(update_fields=["first_name"])
        for query in ("?approval_status__exact=APPROVED", "?q=test-mobile"):
            rows = self.csv_rows(self.action(Op.EXPORT, query=query, across=True))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[1][0], "'=1+1")
            self.assertEqual(rows[1][1], self.user.email)
            self.assertEqual(rows[1][7], "1")
            for secret in (self.user.password, token, self.profile.verified_email_hash):
                self.assertNotIn(secret, str(rows))
        self.assertEqual(MobileAdminEvent.objects.count(), 2)

    def test_csv_channel_permissions_and_consent_are_independent(self):
        self.enable_login()
        self.allow(Op.EMAIL)
        self.selection.update(email_marketing_opt_in=True)
        self.assertEqual(self.csv_rows(self.action(Op.EMAIL)), [["E-mail"], [self.user.email]])
        with self.assertRaises(PermissionDenied):
            export_profiles(self.staff, self.selection, Op.WHATSAPP, REASON)
        self.allow(Op.WHATSAPP)
        self.assertEqual(self.csv_rows(self.action(Op.WHATSAPP)), [["WhatsApp"]])
        self.selection.update(email_marketing_opt_in=False, whatsapp_marketing_opt_in=True)
        self.assertEqual(self.csv_rows(self.action(Op.EMAIL)), [["E-mail"]])
        rows = self.csv_rows(self.action(Op.WHATSAPP))
        self.assertEqual(rows, [["WhatsApp"], ["'" + self.profile.phone]])
        self.selection.update(approval_status="BLOCKED")
        self.assertEqual(self.csv_rows(self.action(Op.WHATSAPP)), [["WhatsApp"]])

    def test_csv_email_rechecks_current_address(self):
        self.enable_login()
        self.allow(Op.EMAIL)
        self.selection.update(email_marketing_opt_in=True)
        self.user.email = "changed@example.invalid"
        self.user.save(update_fields=["email"])
        self.assertEqual(self.csv_rows(self.action(Op.EMAIL)), [["E-mail"]])

    def test_revoke_is_limited_to_selected_profiles(self):
        self.allow(Op.REVOKE)
        self.enable_login()
        other = User.objects.create_user(username="other-user", password=self.password)
        other.email = "other@example.invalid"
        other.save(update_fields=["email"])
        other.groups.add(Group.objects.get(name=ACCESS_GROUP))
        MobileUserProfile.objects.create(
            user=other, phone="+12025550133", approval_status="APPROVED",
            email_verified_at=timezone.now(),
        )
        selected = self.issue()
        preserved = login(
            username=other.username, password=self.password, remote_addr="192.0.2.6"
        )[1]
        self.action(Op.REVOKE)
        with self.assertRaises(MobileAccessError):
            authenticate_session(selected)
        self.assertEqual(authenticate_session(preserved)[0], other)


@skipUnlessDBFeature("has_select_for_update", "has_select_for_update_of")
class MobileLockingTests(TransactionTestCase):
    def test_concurrent_login_and_block_leave_no_live_session(self):
        password = token_hex(24)
        user = User.objects.create_user(
            username="test-race", password=password, email="race@example.invalid"
        )
        group, _ = Group.objects.get_or_create(name=ACCESS_GROUP)
        user.groups.add(group)
        actor = User.objects.create_user(username="test-operator", is_staff=True)
        actor.user_permissions.add(*Permission.objects.filter(
            content_type__app_label="mobile_accounts",
            codename__in=["view_mobileuserprofile", Op.BLOCK.permission],
        ))
        MobileAccessSettings.objects.create()
        profile = MobileUserProfile.objects.create(
            user=user, phone="+12025550135", approval_status="APPROVED",
            email_verified_at=timezone.now(),
        )
        start = Barrier(2, timeout=10)

        def sign_in():
            try:
                start.wait()
                login(username=user.username, password=password, remote_addr="192.0.2.7")
            except MobileAccessError as exc:
                self.assertEqual(exc.code, "access_denied")
            finally:
                connections.close_all()

        def block():
            try:
                start.wait()
                apply_profile_action(
                    actor, MobileUserProfile.objects.filter(pk=profile.pk), Op.BLOCK, REASON
                )
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [pool.submit(sign_in), pool.submit(block)]
            for result in results:
                result.result(timeout=30)
        profile.refresh_from_db()
        self.assertEqual(profile.approval_status, "BLOCKED")
        self.assertFalse(profile.sessions.filter(revoked_at__isnull=True).exists())
        self.assertEqual(MobileAdminEvent.objects.get().operation, Op.BLOCK)


class MobileCSVTests(SimpleTestCase):
    def test_formula_prefixes_and_controls(self):
        for value in ("=1", "+1", "-1", "@item", " \t=1", "\r\n+2", "\u200b@item", "＝1"):
            self.assertTrue(safe_cell(value).startswith("'"))
        self.assertEqual(safe_cell('texto;"normal"'), 'texto;"normal"')
        self.assertNotIn("\n", safe_cell("linha\nseguinte"))
