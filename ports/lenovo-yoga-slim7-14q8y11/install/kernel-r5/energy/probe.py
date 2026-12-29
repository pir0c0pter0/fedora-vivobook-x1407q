"""Temporary local shutdown trace for the current Yoga boot only."""
import fcntl
import json
import os
from pathlib import Path
import sys
import time


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def lid_device(root=Path("/sys/bus/platform/devices/gpio-keys/input")):
    # Device numbers change across boots. Restrict reads to a single SW_LID.
    matches = [event for event in root.glob("input*/event[0-9]*")
               if read(event.parent / "capabilities/sw") == "1"]
    return Path("/dev/input") / matches[0].name if len(matches) == 1 else None


def lid(device=None):
    if device is None:
        device = lid_device()
    if device is None:
        return "unknown"
    # EVIOCGSW(1) on arm64. Read switch state only.
    try:
        with open(device, "rb", buffering=0) as fd:
            bits = fcntl.ioctl(fd, 0x8001451B, b"\0")
            return "closed" if bits[0] & 1 else "open"
    except OSError:
        return "unknown"


def network():
    pending = {}
    for name in ("NetworkManager", "wpa_supplicant"):
        group = Path("/sys/fs/cgroup/system.slice") / (name + ".service")
        pids = (read(group / "cgroup.procs") or "").split()
        if pids:
            pending[name] = [read(f"/proc/{pid}/wchan") for pid in pids]
    return pending


def record(log, stage, previous=None):
    row = dict(stage=stage, boot=read("/proc/sys/kernel/random/boot_id"),
               kernel=os.uname().release, uptime=round(time.monotonic(), 3),
               lid=lid(), network=network(),
               success=read("/sys/power/suspend_stats/success"),
               fail=read("/sys/power/suspend_stats/fail"))
    key = (row["lid"], tuple(row["network"]), row["success"], row["fail"])
    if previous != key:
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW
        fd = os.open(log, flags, 0o600)
        try:
            os.write(fd, (json.dumps(row) + "\n").encode())
            os.fdatasync(fd)
        finally:
            os.close(fd)
    return key


def watch(log, intervals=(0.25,) * 48 + (5,) * 12 + (30,) * 8):
    last = record(log, "watch")
    for delay in intervals:
        time.sleep(delay)
        last = record(log, "watch", None if delay >= 5 else last)


if __name__ == "__main__":
    mode, output = sys.argv[1:]
    if mode == "watch":
        watch(output)
    elif mode in ("sample", "final"):
        record(output, mode)
    else:
        sys.exit(2)
