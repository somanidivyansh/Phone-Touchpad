# Changelog

All notable changes to **Phone Touchpad** will be documented in this file.

## [1.0.0] - 2026-12-29

### Added
- **Desktop Companion App (`app.py`):** Tkinter dark-mode companion with live QR pairing, 4-digit PIN regeneration, network IP selector, one-click Windows Firewall rule (`-Profile Any`), port-conflict detection, and USB ADB mode.
- **FastAPI + WebSocket Server (`server.py`):** Headless CLI mode, constant-time PIN verification (`hmac.compare_digest`), per-session shutdown token, input clamping, automatic held-button release on disconnect, and smart LAN IP ranking (prioritizing Wi-Fi/hotspot subnets ahead of VPN tunnels).
- **Win32 Native Input (`win_input.py`):** Thread-safe `user32.SendInput` controller with sub-pixel remainder tracking and UTF-16 Unicode typing.
- **Pure-Python QR Encoder (`qr_gen.py`):** Zero-external-QR-dependency generator outputting SVG, Pillow images, and terminal Unicode half-blocks.
- **Android USB Tunnel (`usb_adb.py`):** One-click `adb reverse` setup and browser launch for isolated Wi-Fi environments.
- **Mobile PWA (`static/`):** Full-screen multi-touch touchpad (1/2/3-finger gestures, pinch-to-zoom, Drag Lock, 180° invert, landscape mode), live keyboard & media drawers, and customizable settings.
- **Automation & Tooling:** `start_touchpad.bat` auto-setup launcher, GitHub Actions CI (`ruff` + `pytest`), and unit/integration test suite.
