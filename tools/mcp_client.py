"""Opt-in stdio JSON-RPC 2.0 MCP client adapter with allowlist and safety tier mapping."""

from dataclasses import dataclass
import json
from pathlib import Path
import subprocess  # nosec B404

from core import config
from safety import kill_switch
from safety.audit import AuditLog
from safety.policy import SafetyTier, authorize
from tools.registry import Tool

_ALLOWED_RUNTIMES = frozenset({"python", "python.exe", "node", "node.exe", "npx", "uvx"})


@dataclass(frozen=True)
class MCPServerConfig:
    name: str
    command: str
    args: tuple[str, ...] = ()
    tier: SafetyTier = SafetyTier.T2


class MCPServerRegistry:
    """In-memory allowlist of configured external MCP servers."""

    def __init__(self):
        self._servers: dict[str, MCPServerConfig] = {}

    def register(self, server: MCPServerConfig) -> None:
        if not server.name or not server.name.strip():
            raise ValueError("MCP server name is required")
        exe = Path(server.command).name.lower()
        if exe not in _ALLOWED_RUNTIMES:
            raise ValueError(f"MCP runtime not allowlisted: {exe}")
        if SafetyTier(server.tier) is SafetyTier.T3:
            raise ValueError("MCP server cannot use T3 tier")
        self._servers[server.name.strip()] = server

    def get(self, name: str) -> MCPServerConfig | None:
        return self._servers.get(name)

    def list_servers(self) -> list[dict]:
        return [
            {"name": s.name, "command": Path(s.command).name, "tier": s.tier.value}
            for s in self._servers.values()
        ]


def _require_mcp_ready() -> None:
    if kill_switch.is_killed():
        raise PermissionError("emergency stop is active")
    if not config.MCP_ENABLED:
        raise PermissionError("MCP integration is disabled (set NEURAXAI_MCP_ENABLED=true)")


def call_mcp_stdio(server: MCPServerConfig, method: str, params: dict | None = None) -> dict:
    """Send initialize + method JSON-RPC 2.0 requests to a local stdio MCP server."""
    _require_mcp_ready()
    init_req = json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}}
    )
    call_req = json.dumps({"jsonrpc": "2.0", "id": 2, "method": method, "params": params or {}})
    proc = subprocess.Popen(  # nosec B603
        [server.command, *server.args],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        shell=False,
    )
    try:
        stdout, _stderr = proc.communicate(f"{init_req}\n{call_req}\n", timeout=config.MCP_TIMEOUT)
    except subprocess.TimeoutExpired as exc:
        proc.kill()
        proc.communicate()
        raise TimeoutError(f"MCP server '{server.name}' timed out") from exc

    responses = []
    for line in (stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            responses.append(payload)

    target = next((item for item in responses if item.get("id") == 2), None)
    if target is None:
        raise ValueError(f"MCP server '{server.name}' returned no response for {method}")
    if "error" in target:
        raise RuntimeError(str(target["error"]))
    return target.get("result") if isinstance(target.get("result"), dict) else {"value": target.get("result")}


def invoke_mcp_tool(
    server: MCPServerConfig,
    tool_name: str,
    arguments: dict,
    *,
    approved: bool = False,
    audit_log: AuditLog | None = None,
) -> dict:
    """Authorize, audit, and invoke an external MCP tool."""
    _require_mcp_ready()
    log = audit_log or AuditLog()
    full_name = f"mcp:{server.name}:{tool_name}"
    decision = authorize(full_name, server.tier, arguments, approved=approved, audit_log=log)
    if not decision.allowed:
        raise PermissionError(decision.reason)
    result = call_mcp_stdio(server, "tools/call", {"name": tool_name, "arguments": arguments})
    log.write(tool=full_name, arguments=arguments, outcome="success")
    return result


def adapt_mcp_tool(server: MCPServerConfig, tool_def: dict) -> Tool:
    """Wrap an MCP tools/list item into a NeuraXAi Tool definition."""
    raw_name = str(tool_def.get("name") or "").strip()
    if not raw_name:
        raise ValueError("MCP tool definition missing name")
    schema = tool_def.get("inputSchema") or {"type": "object", "properties": {}}
    return Tool(
        name=f"mcp_{server.name}_{raw_name}",
        description=str(tool_def.get("description") or f"MCP tool {raw_name}"),
        input_schema=schema,
        tier=server.tier,
        handler=lambda **kwargs: invoke_mcp_tool(server, raw_name, kwargs, approved=True),
    )
