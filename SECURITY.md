# Security Policy

## Local-Only Design & Security Model

Phone Touchpad is designed strictly for local-network (`LAN`) or USB (`adb reverse`) control between your phone and your Windows PC:

- **PIN Pairing by Default:** Every session generates a cryptographically random 4-digit PIN (`secrets.randbelow(10000)`) unless overridden with `--pin` or explicitly disabled with `--no-pin`.
- **Constant-Time Verification:** PINs and per-session shutdown tokens are validated with `hmac.compare_digest`.
- **Input Sanitization & Clamping:** Relative cursor moves (`±500`), scroll deltas (`±50`), zoom deltas (`±20`), and text payloads (`≤ 512` chars) are bounded server-side before reaching `user32.SendInput`.
- **Automatic Cleanup:** Any held mouse buttons (`mouse_down`) are automatically released if the WebSocket disconnects mid-drag.
- **No Cloud Telemetry:** Zero external servers, analytics, or cloud relays are used. All traffic stays on your local Wi-Fi/hotspot or USB tunnel.

## Network Recommendations

- **Untrusted / Public Wi-Fi:** Prefer **USB Cable (Android ADB)** mode (`127.0.0.1` loopback tunnel) or connect your laptop to your phone's personal hotspot instead of public Wi-Fi.
- **Keep PIN Enabled:** Avoid `--no-pin` on shared networks.

## Reporting a Vulnerability

If you discover a security issue, please avoid posting exploit details in public issues until a fix is available. Open a GitHub Security Advisory (private vulnerability report) on the repository instead.
