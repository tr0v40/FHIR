"""Verificações locais puras. Não importam Django, libpq ou os executores."""

from copy import deepcopy
from pathlib import Path
import secrets
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mobile_accounts.isolated import runtime  # noqa: E402


class GuardChecks(unittest.TestCase):
    def setUp(self):
        self.scope = runtime.Scope(
            runtime.TEST, "tm_" + secrets.token_hex(16), "test", secrets.token_hex(24)
        )
        self.params = self.scope.parameters()
        self.databases = {"default": self.params}
        self.env = {}
        self.enter_environment = patch.object(runtime, "os", SimpleNamespace(environ=self.env))
        self.enter_environment.start()
        self.addCleanup(self.enter_environment.stop)

    def validate(self, params=None, alias="default", routers=()):
        runtime.validate(self.scope, self.databases, routers, alias, params or self.params)

    def test_fixed_local_postgresql(self):
        self.validate()
        self.assertEqual(self.params["HOST"], "127.0.0.1")
        self.assertEqual(self.params["PORT"], "55432")
        self.assertNotEqual(runtime.ROLES[runtime.DEV], runtime.ROLES[runtime.TEST])
        self.assertNotIn(self.scope.password, repr(self.scope))

    def test_no_direct_settings_activation(self):
        with self.assertRaises(RuntimeError):
            runtime.current()

    def test_extra_alias_router_or_maintenance(self):
        with self.assertRaises(RuntimeError):
            self.validate(alias="__no_db__")
        with self.assertRaises(RuntimeError):
            self.validate(routers=["dummy.router"])
        self.databases["extra"] = {}
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_reject_database_or_driver_overrides(self):
        for key, value in (
            ("NAME", runtime.DEV), ("NAME", "postgres"), ("NAME", None),
            ("HOST", "localhost"), ("PORT", "5432"), ("USER", "postgres"),
            ("ENGINE", "django.db.backends.sqlite3"), ("PASSWORD", ""),
        ):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                self.validate({**self.params, key: value})

    def test_reject_mirror_and_redirect_options(self):
        for section, key in (("OPTIONS", "service"), ("OPTIONS", "hostaddr"),
                             ("OPTIONS", "options"), ("TEST", "MIRROR"), ("TEST", "NAME")):
            changed = deepcopy(self.params)
            changed[section][key] = "elsewhere"
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                self.validate(changed)

    def test_reject_libpq_environment_injected_after_start(self):
        for key in ("PGHOSTADDR", "PGSERVICE", "PGOPTIONS", "PGDATABASE", "PGPASSFILE"):
            self.env.clear()
            self.env[key] = "dummy"
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                self.validate()


if __name__ == "__main__":
    unittest.main()
