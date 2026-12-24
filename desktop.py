"""Stage 18 desktop shell wrapping NeuraXAi's local Waitress + Flask app."""

import importlib
import os
from pathlib import Path
import socket
import threading
import time
import webbrowser

import psutil
from waitress import create_server

from app import app, is_port_in_use
from core import config


class DesktopAlreadyRunningError(RuntimeError):
    """Raised when another NeuraXAi desktop instance already holds the lock."""


class SingleInstanceLock:
    """PID-file single-instance guard stored inside DATA_DIR."""

    def __init__(self, lock_path: str | Path | None = None):
        self.path = Path(lock_path) if lock_path is not None else Path(config.DATA_DIR) / "neuraxai_desktop.lock"
        self._acquired = False

    def acquire(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            try:
                old_pid = int(self.path.read_text(encoding="utf-8").strip())
            except (OSError, ValueError):
                old_pid = None
            if old_pid and old_pid != os.getpid() and psutil.pid_exists(old_pid):
                raise DesktopAlreadyRunningError(f"NeuraXAi desktop is already running (PID {old_pid}).")
        self.path.write_text(str(os.getpid()), encoding="utf-8")
        self._acquired = True

    def release(self) -> None:
        if not self._acquired:
            return
        self._acquired = False
        try:
            if self.path.exists() and self.path.read_text(encoding="utf-8").strip() == str(os.getpid()):
                self.path.unlink()
        except OSError:
            pass

    def __enter__(self) -> "SingleInstanceLock":
        self.acquire()
        return self

    def __exit__(self, *_exc) -> None:
        self.release()


def choose_desktop_port(preferred_port: int | None = None) -> int:
    """Use preferred_port on 127.0.0.1 if free, else pick an ephemeral port."""
    port = preferred_port if preferred_port is not None else config.PORT
    if not is_port_in_use("127.0.0.1", port):
        return port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def start_embedded_server(host: str = "127.0.0.1", port: int = 5000):
    """Start Waitress in a daemon thread and return the server handle."""
    server = create_server(app, host=host, port=port, threads=8)
    thread = threading.Thread(target=server.run, name="neuraxai-desktop-waitress", daemon=True)
    thread.start()
    return server


def launch_desktop(*, open_ui: bool = True, wait_loop=None) -> int:
    """Launch NeuraXAi desktop shell with single-instance lock and clean shutdown."""
    with SingleInstanceLock():
        port = choose_desktop_port(config.PORT)
        url = f"http://127.0.0.1:{port}/"
        server = start_embedded_server("127.0.0.1", port)
        try:
            if open_ui:
                try:
                    webview = importlib.import_module("webview")
                except ImportError:
                    webbrowser.open(url)
                    if wait_loop is not None:
                        wait_loop()
                    else:
                        try:
                            while True:
                                time.sleep(0.5)
                        except KeyboardInterrupt:
                            pass
                else:
                    webview.create_window("NeuraXAi", url, width=1200, height=820)
                    webview.start()
        finally:
            server.close()
    return port


if __name__ == "__main__":
    launch_desktop()
