"""Hardware detection for Zilcho Subs: CPU threads and available graphics acceleration."""
from functools import lru_cache
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess

from . import cpu

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def _cpu_name() -> str:
    try:
        if os.name == "posix" and Path("/proc/cpuinfo").is_file():
            for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.lower().startswith("model name"):
                    name = line.split(":", 1)[1].strip()
                    if name:
                        return " ".join(name.split())
    except OSError:
        pass
    return platform.processor() or platform.machine() or "Processor"


def _dri_nodes() -> list[str]:
    dri = Path("/dev/dri")
    if not dri.is_dir():
        return []
    try:
        return sorted(p.name for p in dri.iterdir() if p.name.startswith("renderD"))
    except OSError:
        return []


def _cuda_device_name() -> str:
    try:
        import ctranslate2
        if ctranslate2.get_cuda_device_count() > 0:
            r = subprocess.run(
                ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                capture_output=True, text=True, timeout=5, creationflags=_NO_WINDOW,
            )
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip().splitlines()[0].strip()
            return "NVIDIA CUDA graphics card"
    except Exception:
        pass
    return ""


def _vulkan_device_name() -> str:
    whisper_cli = shutil.which("whisper-cli")
    if not whisper_cli:
        return ""
    # Prefer vulkaninfo if present (fast, reliable device name)
    vulkaninfo = shutil.which("vulkaninfo")
    if vulkaninfo:
        try:
            r = subprocess.run([vulkaninfo, "--summary"], capture_output=True, text=True,
                               timeout=8, creationflags=_NO_WINDOW)
            if r.returncode == 0:
                names = re.findall(r"deviceName\s*=\s*(.+)", r.stdout)
                for name in names:
                    cleaned = name.strip()
                    if cleaned and "llvmpipe" not in cleaned.lower() and "swiftshader" not in cleaned.lower():
                        return cleaned
        except (OSError, subprocess.SubprocessError):
            pass
    # Fallback: ask whisper-cli itself to list devices or check /dev/dri
    if os.name == "posix" and not _dri_nodes():
        return ""
    try:
        r = subprocess.run([whisper_cli, "--help"], capture_output=True, text=True,
                           timeout=5, creationflags=_NO_WINDOW)
        if r.returncode == 0 and "--no-gpu" in (r.stdout + r.stderr):
            return "Graphics chip (Vulkan)"
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


def detect() -> dict:
    """Inspect CPU and GPU capabilities available to this container."""
    cpu_info = cpu.facts()
    cpu_model = _cpu_name()
    cuda_name = _cuda_device_name()
    vulkan_name = _vulkan_device_name()
    whisper_cli = bool(shutil.which("whisper-cli"))
    dri = _dri_nodes()

    gpu_ready = False
    gpu_backend = "none"
    gpu_name = ""
    gpu_reason = ""

    if cuda_name:
        gpu_ready = True
        gpu_backend = "cuda"
        gpu_name = cuda_name
        gpu_reason = f"NVIDIA graphics ready ({cuda_name})."
    elif vulkan_name:
        gpu_ready = True
        gpu_backend = "vulkan"
        gpu_name = vulkan_name
        gpu_reason = f"Graphics acceleration ready via Vulkan ({vulkan_name})."
    else:
        if os.name == "posix" and not dri:
            gpu_reason = "No graphics device passed to this container. Add /dev/dri in Unraid or Docker to use Intel or AMD graphics."
        elif not whisper_cli:
            gpu_reason = "Graphics speech engine (whisper-cli) is not installed in this environment; using processor."
        else:
            gpu_reason = "No supported graphics chip detected; using processor."

    modes = [
        {
            "id": "hybrid",
            "label": "Graphics + Processor together (fastest for 1 video)",
            "available": gpu_ready,
            "recommended": gpu_ready,
            "note": "Graphics and processor both work on the current video at the same time.",
        },
        {
            "id": "parallel",
            "label": "Graphics + Processor (2 jobs at once: 1 GPU + 1 CPU)",
            "available": gpu_ready,
            "recommended": False,
            "note": "Runs one video on graphics and a second video on the processor at the same time.",
        },
        {
            "id": "gpu",
            "label": "Graphics only (lower processor load)",
            "available": gpu_ready,
            "recommended": False,
            "note": "Keeps your processor freer for Jellyfin, Forge and other server apps.",
        },
        {
            "id": "cpu",
            "label": "Processor only",
            "available": True,
            "recommended": not gpu_ready,
            "note": "Uses your chosen CPU thread count. Always available as a safe fallback.",
        },
    ]

    return {
        "cpu": cpu_info,
        "cpu_name": cpu_model,
        "gpu_ready": gpu_ready,
        "gpu_backend": gpu_backend,
        "gpu_name": gpu_name,
        "gpu_reason": gpu_reason,
        "dri_nodes": dri,
        "whisper_cli": whisper_cli,
        "recommended_mode": "hybrid" if gpu_ready else "cpu",
        "modes": modes,
    }


@lru_cache(maxsize=1)
def facts() -> dict:
    return detect()


def refresh() -> dict:
    facts.cache_clear()
    return facts()
