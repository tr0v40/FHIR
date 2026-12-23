import json
from unittest import TestCase
from unittest.mock import ANY, mock_open, patch

from django.conf import settings
from django.test import override_settings

from . import delivery


SMTP = "django.core.mail.backends.smtp.EmailBackend"
GLOBAL_SENDER = "global@example.invalid"
RECIPIENT = "recipient@example.invalid"


class MobileDeliveryTests(TestCase):
    def setUp(self):
        overrides = override_settings(
            EMAIL_BACKEND=SMTP,
            DEFAULT_FROM_EMAIL=GLOBAL_SENDER,
            TELIX_MOBILE_SMTP_FILE="fake.json",
        )
        overrides.enable()
        self.addCleanup(overrides.disable)
        for name in ("get_connection", "send_mail"):
            mocked = patch.object(delivery, name)
            setattr(self, name, mocked.start())
            self.addCleanup(mocked.stop)

    def send(self):
        delivery._send(RECIPIENT, "Teste", "exemplo", 5)

    def send_with_smtp(self):
        config = dict(
            host="smtp.example.invalid",
            port=587,
            timeout=10,
            username="mobile@example.invalid",
            password="",
        )
        opened = mock_open(read_data=json.dumps(config))
        with patch.object(delivery.Path, "open", opened):
            self.send()
        opened.assert_called_once_with(encoding="utf-8")
        return config

    def test_dedicated_smtp(self):
        config = self.send_with_smtp()
        self.get_connection.assert_called_once_with(
            backend=SMTP, use_tls=True, use_ssl=False, **config
        )
        self.send_mail.assert_called_once_with(
            "Teste", ANY, config["username"], [RECIPIENT],
            connection=self.get_connection.return_value,
        )

    def check_default_delivery(self):
        with patch.object(delivery.Path, "open") as opened:
            self.send()
        opened.assert_not_called()
        self.get_connection.assert_not_called()
        self.send_mail.assert_called_once_with(
            "Teste", ANY, None, [RECIPIENT], connection=None
        )

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_locmem(self):
        self.check_default_delivery()

    @override_settings(TELIX_MOBILE_SMTP_FILE=None)
    def test_no_config(self):
        self.check_default_delivery()

    def test_global_sender_unchanged(self):
        self.send_with_smtp()
        self.assertEqual(settings.DEFAULT_FROM_EMAIL, GLOBAL_SENDER)

    def test_invalid_config_does_not_fall_back(self):
        with patch.object(delivery.Path, "open", mock_open(read_data="{")):
            with self.assertLogs(delivery.logger, level="ERROR") as logs:
                self.send()
        self.assertEqual(
            [r.getMessage() for r in logs.records],
            ["Falha na entrega de e-mail mobile."],
        )
        self.get_connection.assert_not_called()
        self.send_mail.assert_not_called()
