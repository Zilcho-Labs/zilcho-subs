"""How many processor threads this container may really use, and a sensible number to pick."""
import math
import os
from pathlib import Path

MOST = 32  # the largest setting the app accepts


def _affinity() -> int:
    if hasattr(os, "sched_getaffinity"):  # honours Unraid's CPU pinning
        return len(os.sched_getaffinity(0))
    return os.cpu_count() or 1


def _quota(group: Path) -> float:
    """CPUs allowed by Docker's --cpus limit, or 0 when there is none."""
    for files in (("cpu.max",), ("cpu/cpu.cfs_quota_us", "cpu/cpu.cfs_period_us")):
        try:
            values = " ".join((group / f).read_text() for f in files).split()
            quota, period = int(values[0]), int(values[1])
        except (OSError, ValueError, IndexError):
            continue
        if quota > 0 and period > 0:
            return quota / period
    return 0


def facts(group=Path("/sys/fs/cgroup"), affinity=_affinity) -> dict:
    """host: threads the machine offers; available: what a job can use here; limited: the
    container is capped below the machine; recommended: all of a cap, otherwise half, so
    other apps on the server keep room (a rule of thumb, not a measurement)."""
    host = max(1, affinity())
    quota = _quota(Path(group))
    allowed = max(1, min(host, math.ceil(quota))) if quota else host
    available = min(allowed, MOST)
    limited = allowed < host
    recommended = available if limited or available < 4 else available // 2
    return {"host": host, "available": available, "limited": limited, "recommended": recommended}
