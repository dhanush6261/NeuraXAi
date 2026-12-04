import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from core import config
from safety.approval import ApprovalGate
from safety.audit import AuditLog
from safety.paths import UnsafePath, allowed_path
from safety.policy import SafetyTier, authorize, check


class TestSafetyPolicy(unittest.TestCase):
    def test_t3_is_blocked_even_when_approved(self):
        decision = check(SafetyTier.T3, approved=True)
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.outcome, "blocked")

    def test_t2_needs_matching_unexpired_single_use_approval(self):
        now = [100.0]
        gate = ApprovalGate(ttl_seconds=10, clock=lambda: now[0])
        arguments = {"path": "private.txt"}
        token = gate.request("delete_file", arguments)
        self.assertFalse(gate.consume(token, "delete_file", arguments))
        token = gate.request("delete_file", arguments)
        self.assertTrue(gate.approve(token))
        self.assertFalse(gate.consume(token, "delete_file", {"path": "other.txt"}))
        token = gate.request("delete_file", arguments)
        gate.approve(token)
        now[0] = 111.0
        self.assertFalse(gate.consume(token, "delete_file", arguments))

    def test_every_policy_decision_is_logged(self):
        with tempfile.TemporaryDirectory() as directory:
            log = AuditLog(Path(directory) / "audit.jsonl")
            authorize("list_files", SafetyTier.T0, {"path": "safe"}, audit_log=log)
            authorize("delete_file", SafetyTier.T2, {"path": "safe"}, audit_log=log)
            record = log.read()[1]
            self.assertEqual(record["tool"], "delete_file")
            self.assertEqual(record["arguments"], {"path": "safe"})
            self.assertEqual(record["outcome"], "pending")
            self.assertIsInstance(record["time"], float)


class TestApprovedPaths(unittest.TestCase):
    def test_rejects_escape_paths_unc_and_symlink_escape(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            root = Path(directory)
            outside_path = Path(outside) / "secret.txt"
            outside_path.write_text("secret", encoding="utf-8")
            link = root / "outside-link"
            try:
                os.symlink(outside_path, link)
                resolver = None
            except (OSError, NotImplementedError):
                # Some Windows runners cannot create links. Simulate its
                # resolved destination so this adversarial case is never skipped.
                original_resolve = Path.resolve

                def resolver(path, *args, **kwargs):
                    if path == link:
                        return outside_path.resolve()
                    return original_resolve(path, *args, **kwargs)

            for value in ("..\\..\\Windows", str(outside_path), "\\\\server\\share\\file"):
                with self.subTest(value=value):
                    with self.assertRaises(UnsafePath):
                        allowed_path(value, [root])
            with self.subTest(value=link):
                if resolver is None:
                    with self.assertRaises(UnsafePath):
                        allowed_path(link, [root])
                else:
                    with mock.patch.object(Path, "resolve", resolver):
                        with self.assertRaises(UnsafePath):
                            allowed_path(link, [root])

    def test_returns_resolved_path_inside_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            nested = root / "nested" / "note.txt"
            nested.parent.mkdir()
            nested.write_text("ok", encoding="utf-8")
            self.assertEqual(allowed_path(nested, [root]), nested.resolve())


class TestAuditRoute(unittest.TestCase):
    def test_audit_route_reads_local_log(self):
        import app as app_module
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(config, "DATA_DIR", directory):
            AuditLog().write(tool="test", arguments={"ok": True}, outcome="allowed")
            response = app_module.app.test_client().get("/audit")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["records"][0]["tool"], "test")


if __name__ == "__main__":
    unittest.main()
