"""Read-only hardware details for local tools."""
from engines.hardware import system_info as _system_info
def describe_system():
    info = _system_info()
    return f"RAM: {info.get('ram_gb', 'unknown')} GB; CPU cores: {info.get('cpu_cores', 'unknown')}"
