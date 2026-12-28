"""Optional Android ADB over USB helper for zero-Wi-Fi touchpad connections."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class AdbResult:
    ok: bool
    message: str
    devices: list[str]


def find_adb() -> str | None:
    """Locate adb.exe on PATH or common Windows install paths."""
    found = shutil.which("adb")
    if found:
        return found
    for candidate in (
        Path("C:/Android/adb.exe"),
        Path.home() / "AppData/Local/Android/Sdk/platform-tools/adb.exe",
    ):
        if candidate.exists():
            return str(candidate)
    return None


def parse_adb_devices(output: str) -> tuple[list[str], list[str]]:
    """Return (ready_devices, unauthorized_devices) from `adb devices` output."""
    ready: list[str] = []
    unauth: list[str] = []
    for line in output.splitlines()[1:]:
        parts = line.strip().split()
        if len(parts) >= 2:
            serial, state = parts[0], parts[1]
            if state == "device":
                ready.append(serial)
            elif state == "unauthorized":
                unauth.append(serial)
    return ready, unauth


def _run_adb(adb_path: str, *args: str) -> subprocess.CompletedProcess[str]:
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(
        [adb_path, *args],
        capture_output=True,
        text=True,
        timeout=6,
        creationflags=creation_flags,
    )


def connect_usb_touchpad(port: int, url: str, launch_browser: bool = True) -> AdbResult:
    """Forward laptop port to connected Android phone via `adb reverse` and optionally open URL."""
    adb = find_adb()
    if not adb:
        return AdbResult(ok=False, message="ADB not found on this PC.", devices=[])

    try:
        dev_proc = _run_adb(adb, "devices")
    except Exception as exc:
        return AdbResult(ok=False, message=f"Failed to run adb: {exc}", devices=[])

    ready, unauth = parse_adb_devices(dev_proc.stdout)
    if not ready:
        if unauth:
            return AdbResult(
                ok=False,
                message="Phone detected — tap 'Allow USB debugging' on your phone screen.",
                devices=[],
            )
        return AdbResult(
            ok=False,
            message="No Android USB device found. Plug in USB cable & enable USB debugging.",
            devices=[],
        )

    rev_proc = _run_adb(adb, "reverse", f"tcp:{port}", f"tcp:{port}")
    if rev_proc.returncode != 0:
        err = (rev_proc.stderr or rev_proc.stdout).strip() or "adb reverse failed"
        return AdbResult(ok=False, message=err, devices=ready)

    if launch_browser:
        _run_adb(adb, "shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", url)

    return AdbResult(
        ok=True,
        message=f"USB tunnel ready on device {ready[0]}.",
        devices=ready,
    )
