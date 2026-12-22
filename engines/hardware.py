"""Local hardware inspection and conservative model-fit recommendations."""

import platform
# Fixed read-only nvidia-smi query only; no user input is passed.
import subprocess  # nosec B404

import psutil

_GIB = 1024 ** 3


def _nvidia_gpus():
    """Return NVIDIA GPU details, or an empty list when nvidia-smi is unavailable."""
    try:
        # Fixed executable and static arguments; missing nvidia-smi raises OSError.
        result = subprocess.run(  # nosec B603 B607
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            check=True,
            timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return []

    gpus = []
    for line in result.stdout.splitlines():
        name, separator, memory_mb = line.partition(",")
        if not separator:
            continue
        try:
            gpus.append({"name": name.strip(), "vram_gb": round(float(memory_mb.strip()) / 1024, 1)})
        except ValueError:
            continue
    return gpus


def system_info():
    """Return safe local CPU, RAM and optional NVIDIA GPU information."""
    memory = psutil.virtual_memory()
    gpus = _nvidia_gpus()
    return {
        "cpu": platform.processor() or platform.machine() or "Unknown CPU",
        "cpu_cores": psutil.cpu_count(logical=True) or 0,
        "ram_gb": round(memory.total / _GIB, 1),
        "gpus": gpus,
        "accelerator": "CPU only" if not gpus else ", ".join(gpu["name"] for gpu in gpus),
    }


def recommend_models(models, hardware):
    """Annotate registry models; oversize models work but may be slow."""
    gpu_memory = max((gpu["vram_gb"] for gpu in hardware["gpus"]), default=0)
    available_gb = gpu_memory or hardware["ram_gb"]
    recommendations = []
    for model in models:
        size_gb = model.get("size_gb")
        may_be_slow = isinstance(size_gb, (int, float)) and size_gb > available_gb
        recommendations.append({
            **model,
            "available_memory_gb": available_gb,
            "may_be_slow": may_be_slow,
            "recommendation": "may be slow" if may_be_slow else "fits this system",
        })
    return recommendations
