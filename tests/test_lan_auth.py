"""Tests for Stage 21 Office LAN mode authentication, rate limit, and host approval."""

import os
import tempfile
import unittest
from unittest.mock import patch

import app as neurax_app
from core import config
from safety import lan_auth


class LanAuthTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._data_patch = patch.object(config, "DATA_DIR", self.tmp.name)
        self._data_patch.start()
        lan_auth._ATTEMPTS.clear()
        lan_auth._TOTAL_FAILURES.clear()
        self.client = neurax_app.app.test_client()

    def tearDown(self):
        lan_auth._ATTEMPTS.clear()
        lan_auth._TOTAL_FAILURES.clear()
        self._data_patch.stop()
        self.tmp.cleanup()

    def test_loopback_detection_and_passcode_verification(self):
        self.assertTrue(lan_auth.is_loopback_ip("127.0.0.1"))
        self.assertTrue(lan_auth.is_loopback_ip("::1"))
        self.assertFalse(lan_auth.is_loopback_ip("192.168.1.25"))

        with patch.dict(os.environ, {"NEURAXAI_LAN_PASSCODE": "office-2026"}):
            self.assertTrue(lan_auth.verify_passcode("office-2026"))
            self.assertFalse(lan_auth.verify_passcode("wrong"))

    def test_lan_mode_requires_passcode_rate_limit_and_host_approval(self):
        remote_env = {"REMOTE_ADDR": "192.168.1.44"}
        host_env = {"REMOTE_ADDR": "127.0.0.1"}

        with (
            patch.object(config, "LAN_MODE", True),
            patch.object(config, "LAN_REQUIRE_HOST_APPROVAL", True),
            patch.dict(os.environ, {"NEURAXAI_LAN_PASSCODE": "secret99"}),
        ):
            # Unauthenticated LAN client is blocked from /facts and /chat.
            blocked = self.client.get("/facts", environ_base=remote_env)
            self.assertEqual(blocked.status_code, 401)

            # Wrong passcode is rejected.
            bad = self.client.post("/lan/login", json={"passcode": "nope"}, environ_base=remote_env)
            self.assertEqual(bad.status_code, 401)

            # Correct passcode logs in as pending until host approves.
            ok = self.client.post(
                "/lan/login",
                json={"passcode": "secret99", "label": "Desk 2"},
                environ_base=remote_env,
            )
            self.assertEqual(ok.status_code, 200)
            body = ok.get_json()
            self.assertTrue(body["authenticated"])
            self.assertFalse(body["approved"])
            dev_id = body["device"]["id"]

            # Pending device cannot call /facts or host-only /lan/devices.
            pending_facts = self.client.get("/facts", environ_base=remote_env)
            self.assertEqual(pending_facts.status_code, 403)
            host_only = self.client.get("/lan/devices", environ_base=remote_env)
            self.assertEqual(host_only.status_code, 403)

            # Host PC (127.0.0.1) approves the device.
            approved = self.client.post(f"/lan/devices/{dev_id}/approve", environ_base=host_env)
            self.assertEqual(approved.status_code, 200)
            self.assertEqual(approved.get_json()["device"]["status"], "approved")

            # Approved LAN client can now access /facts, but still cannot access host-only /lan/devices.
            allowed_facts = self.client.get("/facts", environ_base=remote_env)
            self.assertEqual(allowed_facts.status_code, 200)
            still_host_only = self.client.get("/lan/devices", environ_base=remote_env)
            self.assertEqual(still_host_only.status_code, 403)

            # Host PC revokes or suspends the device -> immediately blocked again.
            self.client.post(f"/lan/devices/{dev_id}/suspend", environ_base=host_env)
            suspended_facts = self.client.get("/facts", environ_base=remote_env)
            self.assertEqual(suspended_facts.status_code, 403)

            listing = self.client.get("/lan/devices", environ_base=host_env).get_json()
            self.assertEqual(listing["summary"]["total"], 1)
            self.assertEqual(listing["summary"]["suspended"], 1)

            deleted = self.client.delete(f"/lan/devices/{dev_id}", environ_base=host_env)
            self.assertEqual(deleted.status_code, 204)

    def test_lan_logout_clears_session_and_ui_exposes_logout_button(self):
        remote_env = {"REMOTE_ADDR": "192.168.1.44"}
        host_env = {"REMOTE_ADDR": "127.0.0.1"}
        with (
            patch.object(config, "LAN_MODE", True),
            patch.object(config, "LAN_REQUIRE_HOST_APPROVAL", False),
            patch.dict(os.environ, {"NEURAXAI_LAN_PASSCODE": "secret99"}),
        ):
            self.client.post("/lan/login", json={"passcode": "secret99", "label": "Ramu"}, environ_base=remote_env)
            self.assertEqual(self.client.get("/facts", environ_base=remote_env).status_code, 200)
            before = self.client.get("/lan/devices", environ_base=host_env).get_json()
            self.assertTrue(before["devices"][0]["logged_in"])
            out = self.client.post("/lan/logout", environ_base=remote_env)
            self.assertEqual(out.status_code, 200)
            self.assertFalse(out.get_json()["authenticated"])
            after = self.client.get("/lan/devices", environ_base=host_env).get_json()
            self.assertFalse(after["devices"][0]["logged_in"])
            self.assertFalse(after["devices"][0]["online"])
            self.assertEqual(self.client.get("/facts", environ_base=remote_env).status_code, 401)

        import pathlib
        html = pathlib.Path("web/templates/index.html").read_text(encoding="utf-8")
        js = pathlib.Path("web/static/app.js").read_text(encoding="utf-8")
        self.assertIn('id="lan-logout-btn"', html)
        self.assertIn("/lan/logout", js)

    def test_security_headers_and_csrf_origin_check(self):
        with patch.object(config, "LAN_MODE", True):
            resp = self.client.get("/health")
            self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
            self.assertIn("default-src 'self'", resp.headers.get("Content-Security-Policy", ""))

            csrf = self.client.post(
                "/lan/login",
                json={"passcode": "x"},
                headers={"Origin": "https://evil.example.com"},
                environ_base={"REMOTE_ADDR": "192.168.1.44"},
            )
            self.assertEqual(csrf.status_code, 403)

    def test_bruteforce_rate_limit_locks_after_five_failures(self):
        remote_env = {"REMOTE_ADDR": "192.168.1.77"}
        with (
            patch.object(config, "LAN_MODE", True),
            patch.dict(os.environ, {"NEURAXAI_LAN_PASSCODE": "secret99"}),
        ):
            for _ in range(5):
                resp = self.client.post("/lan/login", json={"passcode": "bad"}, environ_base=remote_env)
                self.assertEqual(resp.status_code, 401)
            locked = self.client.post("/lan/login", json={"passcode": "secret99"}, environ_base=remote_env)
            self.assertEqual(locked.status_code, 429)

    def test_serve_refuses_lan_mode_without_passcode(self):
        with (
            patch.object(config, "LAN_MODE", True),
            patch.dict(os.environ, {}, clear=False),
        ):
            os.environ.pop("NEURAXAI_LAN_PASSCODE", None)
            os.environ.pop("NEURAXAI_SECRET_LAN_PASSCODE", None)
            with self.assertRaises(SystemExit):
                neurax_app.serve()


if __name__ == "__main__":
    unittest.main()
