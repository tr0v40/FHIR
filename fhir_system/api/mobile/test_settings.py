from rest_framework.test import APITestCase

from mobile_accounts.models import MobileAccessSettings


class PublicMobileSettingsTests(APITestCase):
    url = "/api/mobile/v1/settings/"

    def assert_flags(self, registration, approval, biometric, maintenance):
        response = self.client.get(self.url, HTTP_AUTHORIZATION="Token invalid")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(response.json(), {
            "status": "success",
            "data": {
                "registration_enabled": registration,
                "approval_required": approval,
                "biometric_enabled": biometric,
                "maintenance_mode": maintenance,
            },
        })

    def test_only_public_flags_for_each_policy(self):
        config = MobileAccessSettings.objects.create(access_mode="RESTRICTED")
        self.assert_flags(False, False, True, False)
        config.access_mode = "APPROVAL_REQUIRED"
        config.save()
        self.assert_flags(True, True, True, False)
        config.access_mode = "PUBLIC"
        config.save()
        self.assert_flags(True, False, True, False)

    def test_disabled_registration_and_biometrics(self):
        MobileAccessSettings.objects.create(registration_enabled=False, biometric_enabled=False)
        self.assert_flags(False, False, False, False)

    def test_maintenance_disables_registration_and_biometrics(self):
        MobileAccessSettings.objects.create(maintenance_mode=True)
        self.assert_flags(False, False, False, True)

    def test_missing_or_invalid_config_is_unavailable_without_creation(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["code"], "access_unavailable")
        self.assertFalse(MobileAccessSettings.objects.exists())
        MobileAccessSettings.objects.create(access_mode="UNKNOWN")
        self.assertEqual(self.client.get(self.url).status_code, 503)

    def test_public_route_is_read_only(self):
        for method in (self.client.post, self.client.put, self.client.patch, self.client.delete):
            response = method(self.url)
            self.assertEqual(response.status_code, 405)
            self.assertEqual(response.data["code"], "method_not_allowed")
        self.assertFalse(MobileAccessSettings.objects.exists())
