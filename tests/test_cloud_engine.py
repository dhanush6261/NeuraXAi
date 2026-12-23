"""Tests for Stage 17 opt-in CloudEngine adapter, privacy gate, and zero-secret-leak."""

import os
import socket
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import app as neurax_app
from core import config
from engines.cloud_engine import CloudEngine, CloudPrivacyError
from safety.audit import AuditLog


def _fake_addrinfo():
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]


class CloudEngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._data_patch = patch.object(config, "DATA_DIR", self.tmp.name)
        self._data_patch.start()
        self.client = neurax_app.app.test_client()

    def tearDown(self):
        self._data_patch.stop()
        self.tmp.cleanup()

    def test_privacy_gate_blocks_disabled_no_consent_and_missing_key(self):
        with patch.object(config, "CLOUD_ENABLED", False):
            with self.assertRaises(CloudPrivacyError):
                CloudEngine(consent=True).chat([{"role": "user", "content": "hi"}])

        with patch.object(config, "CLOUD_ENABLED", True):
            with self.assertRaises(CloudPrivacyError):
                CloudEngine(consent=False).chat([{"role": "user", "content": "hi"}])

            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("NEURAXAI_SECRET_CLOUD_API_KEY", None)
                with self.assertRaises(CloudPrivacyError):
                    CloudEngine(consent=True).chat([{"role": "user", "content": "hi"}])

    def test_cloud_chat_returns_reply_and_never_logs_secret(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"choices": [{"message": {"content": "Cloud hello"}}]}
        mock_resp.raise_for_status = MagicMock()
        with (
            patch.object(config, "CLOUD_ENABLED", True),
            patch.dict(os.environ, {"NEURAXAI_SECRET_CLOUD_API_KEY": "sk-topsecret-9999"}),
            patch("safety.net.socket.getaddrinfo", return_value=_fake_addrinfo()),
            patch("engines.cloud_engine.requests.post", return_value=mock_resp) as post_mock,
        ):
            reply = CloudEngine(consent=True).chat([{"role": "user", "content": "private prompt"}])
            self.assertEqual(reply, "Cloud hello")
            self.assertEqual(
                post_mock.call_args.kwargs["headers"]["Authorization"],
                "Bearer sk-topsecret-9999",
            )

        audit_text = str(AuditLog().read())
        self.assertNotIn("sk-topsecret-9999", audit_text)
        self.assertNotIn("private prompt", audit_text)

    def test_hybrid_status_masks_key_and_chat_requires_consent(self):
        with (
            patch.object(config, "CLOUD_ENABLED", True),
            patch.dict(os.environ, {"NEURAXAI_SECRET_CLOUD_API_KEY": "sk-live-5678"}),
        ):
            status = self.client.get("/hybrid/status").get_json()
            self.assertTrue(status["cloud_enabled"])
            self.assertTrue(status["api_key_configured"])
            self.assertEqual(status["masked_key"], "***5678")

            denied = self.client.post("/hybrid/chat", json={"message": "hi", "consent": False})
            self.assertEqual(denied.status_code, 403)

            with patch("engines.cloud_engine.CloudEngine.chat", return_value="Hybrid reply"):
                ok = self.client.post("/hybrid/chat", json={"message": "hi", "consent": True})
                self.assertEqual(ok.status_code, 200)
                self.assertEqual(ok.get_json()["reply"], "Hybrid reply")


if __name__ == "__main__":
    unittest.main()
