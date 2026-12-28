<div align="center">

<img src="docs/assets/banner.svg" alt="Phone Touchpad Banner" width="100%" />

<br />

# Phone Touchpad

**Turn any Android or iPhone browser into a low-latency wireless or USB touchpad, keyboard, and media remote for Windows.**

[![CI](https://img.shields.io/github/actions/workflow/status/somanidivyansh/Phone-Touchpad/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI)](https://github.com/somanidivyansh/Phone-Touchpad/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Platform Windows](https://img.shields.io/badge/Platform-Windows-0078D6?style=for-the-badge&logo=windows&logoColor=white)](#install-on-your-windows-laptop)
[![FastAPI](https://img.shields.io/badge/FastAPI-WebSockets-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PWA Ready](https://img.shields.io/badge/Mobile-PWA%20Ready-5A0FC8?style=for-the-badge&logo=pwa&logoColor=white)](#install-as-a-phone-app-pwa)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)](LICENSE)
[![Stars](https://img.shields.io/github/stars/somanidivyansh/Phone-Touchpad?style=for-the-badge&logo=github&color=F59E0B)](https://github.com/somanidivyansh/Phone-Touchpad/stargazers)

<br />

[**↓ Download ZIP**](https://github.com/somanidivyansh/Phone-Touchpad/archive/refs/heads/main.zip) · [**⚡ Laptop Setup**](#install-on-your-windows-laptop) · [**✨ Gestures**](#supported-gestures--controls) · [**🛠 Troubleshooting**](#problems-solved--troubleshooting) · [**📐 Architecture**](#architecture)

Built by [**@somanidivyansh**](https://github.com/somanidivyansh)

</div>

---

## The Problem & Why You Need Phone Touchpad

Your laptop is plugged into the TV across the room, your wireless mouse just died mid-work, your built-in trackpad is acting up, or you're presenting slides and tired of walking back to the desk just to click, scroll, type, or adjust volume.

**You already have a high-precision multi-touch screen in your pocket — your phone.**

### Built for Real Everyday Situations

| Situation | How Phone Touchpad Helps |
| :--- | :--- |
| **Couch / TV / Monitor Setup** | Laptop connected to a TV or external screen over HDMI? Control the cursor, scroll, type searches, and hit Play/Pause or Volume +/- from your couch. |
| **Dead Mouse or Broken Trackpad** | Forgot your mouse while traveling, battery died, or laptop trackpad stopped responding? Instant full-screen multi-touch trackpad + Left/Right/Drag-Lock buttons in seconds. |
| **Presentations & Demos** | Walk freely around the room while advancing slides, switching windows (`Alt+Tab` / `Win+Tab`), zooming in (`Pinch`), or jumping back/forward in docs. |
| **Quick Typing & Shortcuts From Bed** | Open the built-in keyboard drawer to type full Unicode text or tap one-hand shortcuts (`Copy`, `Paste`, `Undo`, `Win+D`, `Esc`) without leaning over the laptop. |

### Why Phone Touchpad Instead of Other Remote Apps?

Most remote-mouse tools force you to install bloated phone apps, create accounts, pay to unlock keyboard/gestures, or fail completely on isolated campus/hotel Wi-Fi networks or behind active VPNs. **Phone Touchpad** runs locally on your Windows laptop and serves a zero-install, full-screen **Progressive Web App (PWA)** straight to your phone's browser.

| Feature | Phone Touchpad | Typical Remote Mouse Apps |
| :--- | :--- | :--- |
| **Phone App Required** | **None** — runs in Chrome/Safari (installable PWA) | Separate Android/iOS store app + ads/paywalls |
| **Pairing** | **1-Tap QR Code** (embeds URL + 4-digit PIN) | Manual IP typing or account login |
| **VPN / Multi-Adapter Smart** | **Auto-prioritizes `192.168.x` / `10.x` Wi-Fi** over VPN tunnels | Often binds to unreachable VPN/virtual IP |
| **Isolated Wi-Fi Fallback** | **1-Click USB Cable (`adb reverse`)** mode | Stops working completely |
| **Privacy** | **100% local LAN/USB** — zero cloud, zero telemetry | Cloud relays or telemetry SDKs |
| **Input Precision** | Native Win32 `SendInput` + sub-pixel remainders | Basic OS hooks or simulated jitter |

---

## Product Showcase

### Desktop Companion & Phone Touchpad
<div align="center">
  <img src="docs/assets/preview-showcase.png" alt="Desktop QR Companion and Real Phone Touchpad Screen" width="100%" />
</div>

### Phone UI: Touchpad, Keyboard, Media & Settings
<div align="center">
  <img src="docs/assets/mobile-gestures-settings.png" alt="Real Phone UI showing Touchpad, Keyboard Drawer, Media Controls, and Settings" width="100%" />
</div>

### USB Cable (Android ADB) Mode & How It Works
<div align="center">
  <img src="docs/assets/usb-adb-mode.png" alt="USB Cable ADB Mode and Architecture Flow" width="100%" />
</div>

---

## Install on Your Windows Laptop

### Prerequisites
- **Windows 10 or Windows 11**
- **Python 3.11+** ([python.org](https://www.python.org/downloads/) — check **"Add python.exe to PATH"** during installation; includes Tkinter by default)
- *(Optional, for USB mode only)* **Android Platform Tools (`adb`)** on `PATH` or at `C:\Android\adb.exe` / `%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe`

### Option A — 1-Click Launch (Download ZIP)

1. Download [**Phone-Touchpad-main.zip**](https://github.com/somanidivyansh/Phone-Touchpad/archive/refs/heads/main.zip) and extract the folder anywhere (e.g., `Desktop\Phone-Touchpad-main`).
2. Double-click **[`start_touchpad.bat`](start_touchpad.bat)**.
   - On first run, it automatically creates an isolated `.venv` and installs `requirements.txt` if the packages are not already installed globally, then opens the **Phone Touchpad** window.

### Option B — Developer Setup (`git clone`)

```powershell
git clone https://github.com/somanidivyansh/Phone-Touchpad.git
cd Phone-Touchpad
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

> **Optional — Pin to Desktop / Start Menu:** Right-click [`start_touchpad.bat`](start_touchpad.bat) → **Show more options → Send to → Desktop (create shortcut)** so you can launch it anytime in one click.

---

## Connect Your Phone

| Mode | How to Connect | Best For |
| :--- | :--- | :--- |
| **Wi-Fi / Hotspot** | Make sure your phone and laptop are on the same Wi-Fi (or connect your laptop to your phone's hotspot), then scan the QR code with your phone camera. | Home Wi-Fi & mobile hotspot |
| **USB Cable (Android)** | Enable **Developer Options → USB Debugging** on your Android phone, plug in the USB cable, switch to **USB Cable (Android)**, and click **Connect & Open on Phone (USB)**. | Campus / office / hotel Wi-Fi that blocks device-to-device traffic |

---

## Supported Gestures & Controls

| Gesture / Control | Action |
| :--- | :--- |
| **1-finger drag** | Move cursor (with configurable sensitivity & pointer acceleration) |
| **1-finger tap** | Left click |
| **1-finger double-tap & drag** | Drag and drop / text selection *(toggle in Settings)* |
| **2-finger tap** | Right click |
| **2-finger drag** | Smooth vertical & horizontal scrolling *(Natural Scrolling toggle)* |
| **2-finger pinch** | Zoom (`Ctrl + Scroll`) |
| **3-finger tap** | Middle click |
| **3-finger swipe left / right** | Browser Back / Forward |
| **3-finger swipe up / down** | Task View (`Win + Tab`) / Show Desktop (`Win + D`) |
| **Keyboard Drawer (`⌨`)** | Live Unicode typing (including emojis/IME), sticky `Ctrl` / `Alt` / `Shift` / `Win` modifiers, and one-tap `Copy`, `Paste`, `Undo`, `Alt+Tab` |
| **Media Drawer (`⏯`)** | Play/Pause, Next/Prev track, Volume Up/Down/Mute, Browser Back/Forward |
| **Invert (`⇅`) & Landscape** | Auto-rotates to landscape in portrait mode, plus 180° flip for left-handed or cable-friendly orientation |
| **Bottom Buttons** | Optional Left, Drag Lock toggle, and Right buttons *(enable in Settings)* |

---

## Install as a Phone App (PWA)

- **Android (Chrome):** Open **Settings (`⚙`)** inside the touchpad UI → **Install Phone App** *(or Chrome menu → **Add to Home screen**)*.
- **iPhone (Safari):** Tap **Share** → **Add to Home Screen**.

---

## Headless CLI Mode & Flags

Run the FastAPI/WebSocket server directly in your terminal without the Tkinter GUI (prints a scannable Unicode QR code in the terminal):

```powershell
python server.py
```

Both `app.py` and `server.py` support:

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--port <PORT>` | `8765` | Custom TCP port for HTTP + WebSocket |
| `--pin <PIN>` | Random 4-digit | Set a fixed pairing PIN |
| `--no-pin` | `False` | Disable PIN pairing *(use only on trusted private networks)* |
| `--host <IP>` | `0.0.0.0` | Bind address (`server.py` only) |
| `--version` | `1.0.0` | Print desktop app version (`app.py` only) |

---

## Problems Solved & Troubleshooting

| Problem | Why It Happens | Solution |
| :--- | :--- | :--- |
| **QR code loads forever / times out on phone (VPN active)** | VPNs (like Cloudflare WARP, Tailscale, or corporate VPNs) route `8.8.8.8` through a virtual `172.x` / `100.x` tunnel interface, causing naive IP lookups to pick the VPN IP instead of Wi-Fi. | **Built-in fix:** `server.py` ranks `192.168.x` and `10.x` LAN subnets ahead of VPN/virtual interfaces automatically. You can also switch **Network IP** in the dropdown and click **Refresh**. |
| **Phone still cannot open the page on Wi-Fi** | Windows often marks new Wi-Fi networks/hotspots as **Public**, blocking inbound connections. Also, clicking *Cancel* on an earlier Windows Firewall prompt creates a hidden **Block** rule for `python.exe` on Public networks. | Click **Allow Firewall Port** in the app (adds an inbound `Profile Any` rule for port `8765`), **and** set your Wi-Fi network profile to **Private** in Windows **Settings → Network & internet → Wi-Fi** (or remove any `Block` rule for Python in Windows Defender Firewall). |
| **Campus / hotel / office Wi-Fi blocks connection** | Public/institutional routers enable **AP/Client Isolation**, preventing phones and laptops on the same Wi-Fi from talking to each other. | Switch to **USB Cable (Android)** mode in the desktop app (`adb reverse` tunnels traffic over USB `127.0.0.1`), or connect your laptop to your phone's personal hotspot. |
| **`● Port In Use` or wrong PIN error** | Another instance of Phone Touchpad (or another app) is already listening on port `8765`. | Close the older Phone Touchpad window, or launch with a custom port: `python app.py --port 8766`. |
| **`Windows blocked input (Error 5: Access Denied)`** | Windows UIPI blocks non-elevated apps from sending input into elevated ("Run as Administrator") windows like Task Manager or Admin terminals. | Launch `start_touchpad.bat` normally for regular apps, or run the launcher as Administrator if you need to control elevated windows. |
| **`ADB not detected` or `unauthorized` in USB mode** | Android Platform Tools (`adb.exe`) is not installed/on `PATH`, or the phone hasn't trusted the laptop yet. | Install Android Platform Tools (or extract `adb.exe` to `C:\Android\adb.exe`), enable **USB Debugging**, unlock your phone, and tap **Allow USB debugging**. |
| **Fullscreen / vibration doesn't trigger on iPhone** | iOS Safari restricts the Web Fullscreen API and `navigator.vibrate` outside Home-Screen web apps. | Tap **Share → Add to Home Screen** on iOS Safari for the best full-screen PWA experience. |

---

## Architecture

```mermaid
flowchart LR
    Phone["Phone Browser / PWA<br/>(static/app.js)"]
    WS["WebSocket /ws<br/>(PIN Auth + JSON Events)"]
    Server["FastAPI Server<br/>(server.py)"]
    Win["Win32 SendInput<br/>(win_input.py)"]
    ADB["Android ADB Tunnel<br/>(usb_adb.py)"]
    GUI["Desktop Companion<br/>(app.py + qr_gen.py)"]

    Phone -- "rAF Batched Touch / Keys" --> WS
    WS --> Server
    Server -- "Clamped Deltas & Unicode" --> Win
    GUI -- "Starts Uvicorn & Renders QR" --> Server
    GUI -- "adb reverse tcp:8765" --> ADB
    ADB -. "USB Loopback 127.0.0.1" .-> Phone
```

### Project Layout

```text
Phone-Touchpad/
├── app.py                   # Tkinter desktop companion app (QR, Wi-Fi/USB modes, status)
├── server.py                # FastAPI HTTP + WebSocket server & CLI entrypoint
├── win_input.py             # ctypes user32.SendInput wrapper with sub-pixel tracking
├── qr_gen.py                # Pure-Python QR encoder (SVG, terminal half-blocks, Pillow)
├── usb_adb.py               # Android ADB reverse port-forwarding helper
├── start_touchpad.bat       # Windows 1-click launcher (auto-sets up .venv if needed)
├── static/
│   ├── index.html           # Edge-to-edge mobile touchpad UI & drawers
│   ├── styles.css           # Dark-mode responsive layout & animations
│   ├── app.js               # Multi-touch gesture engine, rAF batching, WS client
│   ├── manifest.webmanifest # Installable landscape PWA manifest
│   └── sw.js                # Network-first service worker
├── tests/
│   └── test_touchpad.py     # Unit & integration tests (mocked Win32 & FastAPI TestClient)
└── docs/assets/             # README banner & real UI screenshots
```

---

## Development, Testing & Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development guidelines, [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for community standards, and [CHANGELOG.md](CHANGELOG.md) for release notes. To run tests and linting locally:

```powershell
python -m pip install -r requirements-dev.txt
ruff check .
pytest -v
```

---

## Security & Privacy

See [SECURITY.md](SECURITY.md) for the local-only security model (constant-time PIN verification, per-session shutdown tokens, input clamping, and automatic button release on disconnect).

---

## Author & License

Created by [**@somanidivyansh**](https://github.com/somanidivyansh) • Released under the [MIT License](LICENSE).
