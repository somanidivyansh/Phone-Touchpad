# Contributing to Phone Touchpad

Thank you for helping improve **Phone Touchpad**!

## Development Setup

```powershell
git clone https://github.com/somanidivyansh/Phone-Touchpad.git
cd Phone-Touchpad
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

## Running Checks

Before opening a pull request, run linting and the test suite:

```powershell
ruff check .
pytest -v
```

## Where to Make Changes

- **Desktop GUI (`app.py`):** Tkinter pairing window, QR display, Wi-Fi/USB switching, firewall button, port-conflict checks.
- **Server & Protocol (`server.py`):** FastAPI routes, WebSocket `/ws` auth/dispatch, LAN IP ranking (`_ip_priority`), input clamping.
- **Windows Input (`win_input.py`):** `user32.SendInput` bindings, `VIRTUAL_KEYS` / `EXTENDED_KEYS` mappings, sub-pixel tracking.
- **Phone Touchpad UI (`static/`):** HTML/CSS layout, multi-touch gesture engine (`app.js`), PWA manifest & service worker.
- **QR Encoder (`qr_gen.py`) & USB (`usb_adb.py`):** Pure-Python QR generator and Android ADB tunnel helper.

## Privacy & Security Rules for PRs

- Never commit `.env` files, personal IPs, hostnames, or device identifiers.
- Keep unit tests using mocked `RecordingController` and RFC 5737 documentation IPs (`192.0.2.0/24`).
- Ensure any new WebSocket message types validate and clamp inputs server-side in `server.py`.
