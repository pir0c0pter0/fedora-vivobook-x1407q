"""Capture Yoga battery and external power state at the two ends of a power cycle."""
import json
import os
from pathlib import Path
import sys
import time


def read(path, parse=int):
    try:
        return parse(path.read_text().strip())
    except (OSError, ValueError):
        return None


def capture(stage, log, base=Path("/sys/class"), pause=time.sleep):
    supply = base / "power_supply"
    battery = supply / "qcom-battmgr-bat"
    for attempt in range(25 if stage == "boot" else 1):
        if attempt:
            pause(0.25)
        remaining = read(battery / "energy_now")
        status = read(battery / "status", str)
        if remaining and status and status != "Unknown" and read(supply / "qcom-battmgr-usb/online") is not None:
            break

    row = dict(stage=stage, boot=read(Path("/proc/sys/kernel/random/boot_id"), str),
               uptime=round(time.monotonic(), 3), rtc=read(base / "rtc/rtc1/since_epoch"),
               energy_now=remaining, status=status)
    for field in ("energy_full", "capacity", "power_now", "voltage_now", "temp"):
        row[field] = read(battery / field)
    row["online"] = {p.parent.name: read(p) for p in supply.glob("*/online")}
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW
    fd = os.open(log, flags, 0o600)
    try:
        os.write(fd, (json.dumps(row) + "\n").encode())
        os.fdatasync(fd)
    finally:
        os.close(fd)
    return row


if __name__ == "__main__":
    phase, output = sys.argv[1:]
    if phase not in ("boot", "stop", "baseline"):
        sys.exit(2)
    capture(phase, output)
