"""Schema validation, policy checks and bounded execution for local tools."""

from dataclasses import dataclass
from multiprocessing import get_context
from queue import Empty

from safety import kill_switch
from safety.audit import AuditLog
from safety.policy import authorize


@dataclass(frozen=True)
class ToolResult:
    ok: bool
    output: object = None
    error: str | None = None

    def as_untrusted_prompt(self, tool_name):
        if not self.ok:
            return f"[Tool output — untrusted data from {tool_name}]\nError: {self.error}"
        return f"[Tool output — untrusted data from {tool_name}]\n{self.output}"


class ToolExecutor:
    def __init__(self, registry, *, audit_log=None, timeout_seconds=2.0, max_calls_per_turn=1):
        self.registry = registry
        self.audit_log = audit_log or AuditLog()
        self.timeout_seconds = timeout_seconds
        self.max_calls_per_turn = max_calls_per_turn

    def execute(
        self,
        name,
        arguments,
        *,
        approval_token=None,
        approval_gate=None,
        calls_this_turn=0,
        dry_run=False,
    ):
        if kill_switch.is_killed():
            self.audit_log.write(tool=name, arguments=arguments, outcome="killed")
            return ToolResult(False, error="emergency stop is active")
        tool = self.registry.get(name)
        if tool is None:
            return ToolResult(False, error="unknown tool")
        error = _validate(arguments, tool.input_schema)
        if error:
            self.audit_log.write(tool=name, arguments=arguments, outcome="invalid")
            return ToolResult(False, error=error)
        if calls_this_turn >= self.max_calls_per_turn:
            self.audit_log.write(tool=name, arguments=arguments, outcome="limit")
            return ToolResult(False, error="tool call limit reached")
        approved = bool(
            approval_token
            and approval_gate
            and approval_gate.consume(approval_token, name, arguments)
        )
        decision = authorize(name, tool.tier, arguments, approved=approved, audit_log=self.audit_log)
        if not decision.allowed:
            return ToolResult(False, error=decision.reason)
        if dry_run:
            self.audit_log.write(tool=name, arguments=arguments, outcome="dry_run")
            return ToolResult(
                True,
                output={
                    "dry_run": True,
                    "tool": name,
                    "tier": tool.tier.value,
                    "arguments": arguments,
                },
            )
        # A thread cannot be safely killed in Python. Run tools in a child
        # process instead, so a timeout really terminates the running code.
        context = get_context("spawn")
        results = context.Queue()
        process = context.Process(target=_run_tool, args=(tool.handler, arguments, results))
        process.start()
        process.join(self.timeout_seconds)
        if process.is_alive():
            process.terminate()
            process.join()
            self.audit_log.write(tool=name, arguments=arguments, outcome="timeout")
            return ToolResult(False, error="tool timed out")
        try:
            status, value = results.get(timeout=0.5)
        except Empty:
            self.audit_log.write(tool=name, arguments=arguments, outcome="error")
            return ToolResult(False, error="tool exited without a result")
        if status == "error":
            self.audit_log.write(tool=name, arguments=arguments, outcome="error")
            return ToolResult(False, error=value)
        self.audit_log.write(tool=name, arguments=arguments, outcome="success")
        return ToolResult(True, output=value)


def _run_tool(handler, arguments, results):
    try:
        results.put(("ok", handler(**arguments)))
    except Exception as error:
        results.put(("error", str(error)))


def _validate(arguments, schema):
    if not isinstance(arguments, dict):
        return "tool arguments must be an object"
    required = schema.get("required", [])
    properties = schema.get("properties", {})
    if any(key not in arguments for key in required):
        return "missing required tool arguments"
    if schema.get("additionalProperties") is False and any(key not in properties for key in arguments):
        return "unexpected tool arguments"
    for key, value in arguments.items():
        expected = properties.get(key, {}).get("type")
        if expected == "string" and not isinstance(value, str):
            return f"{key} must be a string"
        if expected == "number" and (not isinstance(value, (int, float)) or isinstance(value, bool)):
            return f"{key} must be a number"
    return None
