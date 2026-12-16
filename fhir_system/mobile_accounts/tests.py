from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from .models import MobileLoginWindow, MobileUserProfile
from .throttling import (
    ACCOUNT_LIMIT,
    ADDRESS_LIMIT,
    LoginThrottled,
    clear_failures,
    reserve_login,
)


class MobileLoginWindowTests(TestCase):
    def test_account_limit_is_shared_across_addresses_and_expires(self):
        for index in range(ACCOUNT_LIMIT):
            window = reserve_login("mobile-test", f"192.0.2.{index + 1}")
        self.assertNotEqual(window.pk, "mobile-test")
        with self.assertRaises(LoginThrottled):
            reserve_login("MOBILE-TEST", "192.0.2.100")
        MobileLoginWindow.objects.filter(pk=window.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        self.assertEqual(reserve_login("mobile-test", "192.0.2.100").attempts, 1)

    def test_address_limit_survives_account_reset_and_username_changes(self):
        address = "192.0.2.10"
        first = reserve_login("mobile-test", address)
        clear_failures(first)
        self.assertFalse(MobileLoginWindow.objects.filter(pk=first.pk).exists())
        self.assertFalse(MobileLoginWindow.objects.filter(pk=address).exists())
        MobileLoginWindow.objects.update(attempts=ADDRESS_LIMIT)
        with self.assertRaises(LoginThrottled):
            reserve_login("another-test", address)

    def test_success_cannot_clear_a_later_reservation(self):
        first = reserve_login("mobile-test", "192.0.2.20")
        second = reserve_login("mobile-test", "192.0.2.21")
        clear_failures(first)
        second.refresh_from_db()
        self.assertEqual(second.attempts, 2)


class MobileEmailTests(TestCase):
    def test_timestamp_without_address_evidence_is_not_backfilled(self):
        user = get_user_model().objects.create_user(
            username="legacy-test", email="legacy@example.invalid"
        )
        profile = MobileUserProfile.objects.create(user=user, phone="+12025550124")
        MobileUserProfile.objects.filter(pk=profile.pk).update(email_verified_at=timezone.now())
        profile.refresh_from_db()
        profile.approval_status = "APPROVED"
        profile.save()
        self.assertFalse(profile.email_verified)
        self.assertFalse(profile.verified_email_hash)

    def test_empty_email_or_future_confirmation_is_invalid(self):
        user = get_user_model().objects.create_user(username="empty-test")
        profile = MobileUserProfile.objects.create(
            user=user, phone="+12025550125", email_verified_at=timezone.now()
        )
        self.assertFalse(profile.email_verified)
        user.email = "future@example.invalid"
        user.save(update_fields=["email"])
        profile.email_verified_at = timezone.now() + timedelta(days=1)
        profile.save(update_fields=["email_verified_at"])
        self.assertFalse(profile.email_verified)
