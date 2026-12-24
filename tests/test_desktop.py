"""Tests for Stage 18 desktop shell: single-instance lock, port selection, and clean shutdown."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from core import config
import desktop


class DesktopShellTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._data_patch = patch.object(config, "DATA_DIR", self.tmp.name)
        self._data_patch.start()

    def tearDown(self):
        self._data_patch.stop()
        self.tmp.cleanup()

    def test_single_instance_lock_blocks_live_pid_and_recovers_stale_pid(self):
        lock_file = Path(self.tmp.name) / "neuraxai_desktop.lock"
        lock_file.write_text("999999", encoding="utf-8")

        with patch("desktop.psutil.pid_exists", return_value=True):
            with self.assertRaises(desktop.DesktopAlreadyRunningError):
                desktop.SingleInstanceLock(lock_file).acquire()

        with patch("desktop.psutil.pid_exists", return_value=False):
            with desktop.SingleInstanceLock(lock_file) as lock:
                self.assertEqual(lock.path.read_text(encoding="utf-8"), str(os.getpid()))
        self.assertFalse(lock_file.exists())

    def test_launch_desktop_starts_and_closes_server_cleanly(self):
        fake_server = MagicMock()
        sentinel = Path(self.tmp.name) / "keep.txt"
        sentinel.write_text("preserve user data", encoding="utf-8")

        with (
            patch("desktop.is_port_in_use", return_value=False),
            patch("desktop.start_embedded_server", return_value=fake_server) as start_srv,
            patch("desktop.webbrowser.open") as open_browser,
            patch("desktop.importlib.import_module", side_effect=ImportError("no pywebview")),
        ):
            port = desktop.launch_desktop(open_ui=True, wait_loop=lambda: None)

        self.assertEqual(port, config.PORT)
        start_srv.assert_called_once_with("127.0.0.1", config.PORT)
        open_browser.assert_called_once_with(f"http://127.0.0.1:{config.PORT}/")
        fake_server.close.assert_called_once()
        self.assertTrue(sentinel.exists())


if __name__ == "__main__":
    unittest.main()
