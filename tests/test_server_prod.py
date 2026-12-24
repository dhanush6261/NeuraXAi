"""Production WSGI (Waitress), port-conflict guard, and request-ID logging tests."""

import importlib
import os
import unittest
from unittest import mock

import app as app_module
from core import config


class ProductionServerTests(unittest.TestCase):
    def test_port_config_validates_range(self):
        with mock.patch.dict(os.environ, {"NEURAXAI_PORT": "5055"}):
            reloaded = importlib.reload(config)
            self.assertEqual(reloaded.PORT, 5055)
        for bad in ("0", "70000", "abc"):
            with mock.patch.dict(os.environ, {"NEURAXAI_PORT": bad}):
                reloaded = importlib.reload(config)
                self.assertEqual(reloaded.PORT, 5000)
        importlib.reload(config)

    def test_request_id_header_is_generated_and_propagated(self):
        client = app_module.app.test_client()
        res1 = client.get("/")
        self.assertEqual(res1.status_code, 200)
        self.assertRegex(res1.headers.get("X-Request-ID", ""), r"^[a-f0-9]{12}$")

        res2 = client.get("/", headers={"X-Request-ID": "req-abc.42"})
        self.assertEqual(res2.headers.get("X-Request-ID"), "req-abc.42")

        res3 = client.get("/", headers={"X-Request-ID": "bad header with spaces!"})
        self.assertNotEqual(res3.headers.get("X-Request-ID"), "bad header with spaces!")
        self.assertRegex(res3.headers.get("X-Request-ID", ""), r"^[a-f0-9]{12}$")

    def test_is_port_in_use_detects_bound_socket_and_serve_exits(self):
        with mock.patch("socket.socket") as sock_cls:
            sock_cls.return_value.__enter__.return_value.connect_ex.return_value = 0
            self.assertTrue(app_module.is_port_in_use("127.0.0.1", 5000))
            sock_cls.return_value.__enter__.return_value.connect_ex.return_value = 10061
            self.assertFalse(app_module.is_port_in_use("127.0.0.1", 5000))

        with mock.patch.object(app_module, "is_port_in_use", return_value=True), \
             mock.patch.object(config, "PORT", 5123):
            with self.assertRaises(SystemExit) as ctx:
                app_module.serve()
            self.assertEqual(ctx.exception.code, 1)

    def test_serve_uses_waitress_when_debug_is_false(self):
        with mock.patch.object(app_module, "is_port_in_use", return_value=False), \
             mock.patch.object(config, "DEBUG", False), \
             mock.patch.object(config, "PORT", 5123), \
             mock.patch("waitress.serve") as waitress_mock:
            app_module.serve()
        waitress_mock.assert_called_once_with(
            app_module.app,
            host="127.0.0.1",
            port=5123,
            threads=app_module.config.WAITRESS_THREADS,
        )


if __name__ == "__main__":
    unittest.main()
