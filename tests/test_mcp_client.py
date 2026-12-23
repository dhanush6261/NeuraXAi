"""Tests for Stage 15 MCP client adapter, allowlist, safety tiers, and /mcp routes."""

import json
import subprocess  # nosec B404
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import app as neurax_app
from core import config
from safety import kill_switch
from safety.audit import AuditLog
from safety.policy import SafetyTier
from tools.mcp_client import (
    MCPServerConfig,
    MCPServerRegistry,
    adapt_mcp_tool,
    call_mcp_stdio,
    invoke_mcp_tool,
)


class MCPClientTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._data_patch = patch.object(config, "DATA_DIR", self.tmp.name)
        self._data_patch.start()
        kill_switch.reset()
        self.client = neurax_app.app.test_client()

    def tearDown(self):
        kill_switch.reset()
        self._data_patch.stop()
        self.tmp.cleanup()

    def test_registry_allowlists_runtimes_and_blocks_t3(self):
        reg = MCPServerRegistry()
        reg.register(MCPServerConfig(name="docs", command="python", args=("-m", "demo"), tier=SafetyTier.T1))
        self.assertEqual(len(reg.list_servers()), 1)

        with self.assertRaises(ValueError):
            reg.register(MCPServerConfig(name="bad", command="powershell.exe"))
        with self.assertRaises(ValueError):
            reg.register(MCPServerConfig(name="bad_tier", command="node", tier=SafetyTier.T3))

    def test_call_mcp_stdio_handshake_and_timeout(self):
        server = MCPServerConfig(name="demo", command="python", tier=SafetyTier.T1)
        proc = MagicMock()
        proc.communicate.return_value = (
            json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"capabilities": {}}})
            + "\n"
            + json.dumps({"jsonrpc": "2.0", "id": 2, "result": {"content": [{"text": "ok"}]}})
            + "\n",
            "",
        )
        with (
            patch.object(config, "MCP_ENABLED", True),
            patch("tools.mcp_client.subprocess.Popen", return_value=proc),
        ):
            res = call_mcp_stdio(server, "tools/call", {"name": "ping"})
            self.assertEqual(res["content"][0]["text"], "ok")

        timeout_proc = MagicMock()
        timeout_proc.communicate.side_effect = [
            subprocess.TimeoutExpired(cmd=["python"], timeout=1),
            ("", ""),
        ]
        with (
            patch.object(config, "MCP_ENABLED", True),
            patch("tools.mcp_client.subprocess.Popen", return_value=timeout_proc),
        ):
            with self.assertRaises(TimeoutError):
                call_mcp_stdio(server, "tools/call", {"name": "hang"})
            timeout_proc.kill.assert_called_once()

    def test_invoke_and_adapt_mcp_tool_enforce_safety_and_audit(self):
        server = MCPServerConfig(name="fs", command="node", tier=SafetyTier.T2)
        with patch.object(config, "MCP_ENABLED", True):
            with self.assertRaises(PermissionError):
                invoke_mcp_tool(server, "write_file", {"path": "a.txt"}, approved=False)

            with patch("tools.mcp_client.call_mcp_stdio", return_value={"ok": True}):
                res = invoke_mcp_tool(server, "write_file", {"path": "a.txt"}, approved=True)
                self.assertTrue(res["ok"])
                records = AuditLog().read()
                self.assertEqual(records[-1]["tool"], "mcp:fs:write_file")
                self.assertEqual(records[-1]["outcome"], "success")

        adapted = adapt_mcp_tool(
            server,
            {"name": "read", "description": "Read item", "inputSchema": {"type": "object", "properties": {}}},
        )
        self.assertEqual(adapted.name, "mcp_fs_read")
        self.assertEqual(adapted.tier, SafetyTier.T2)

    def test_mcp_routes_handle_disabled_unknown_and_mocked_call(self):
        status = self.client.get("/mcp/servers")
        self.assertEqual(status.status_code, 200)

        missing = self.client.post("/mcp/call", json={"server": "nope", "tool": "ping"})
        self.assertEqual(missing.status_code, 404)

        demo_server = MCPServerConfig(name="demo_srv", command="python", tier=SafetyTier.T1)
        with patch.dict(neurax_app._MCP_SERVERS._servers, {"demo_srv": demo_server}):
            with patch.object(config, "MCP_ENABLED", False):
                denied = self.client.post("/mcp/call", json={"server": "demo_srv", "tool": "ping"})
                self.assertEqual(denied.status_code, 403)

            with (
                patch.object(config, "MCP_ENABLED", True),
                patch("app.invoke_mcp_tool", return_value={"pong": True}),
            ):
                ok = self.client.post("/mcp/call", json={"server": "demo_srv", "tool": "ping"})
                self.assertEqual(ok.status_code, 200)
                self.assertTrue(ok.get_json()["result"]["pong"])


if __name__ == "__main__":
    unittest.main()
