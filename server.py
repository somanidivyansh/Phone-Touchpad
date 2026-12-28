"""Local Wi-Fi WebSocket server turning any mobile browser into a laptop touchpad."""

from __future__ import annotations

import argparse
import hmac
import ipaddress
import secrets
import socket
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from qr_gen import qr_to_svg, qr_to_terminal
from win_input import InputBackend, WindowsInputController

STATIC_DIR = Path(__file__).resolve().parent / "static"
DEFAULT_PORT = 8765
MAX_DELTA = 500.0
MAX_TEXT_LEN = 512


def _ip_priority(ip: str) -> int:
    """Rank LAN IPv4 addresses so real Wi-Fi/hotspot subnets precede VPN/virtual tunnels."""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return 99
    if ip.startswith("192.168."):
        return 0
    if ip.startswith("10."):
        return 1
    # 172.16.0.0/12 (Docker, WSL, Hyper-V, Cloudflare WARP) & 100.64.0.0/10 (Tailscale/CGNAT)
    if addr.is_private:
        return 2
    return 3


def get_lan_ips() -> list[str]:
    """Return local IPv4 addresses sorted with real Wi-Fi/LAN subnets before VPN tunnels."""
    ips: list[str] = []

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            primary = sock.getsockname()[0]
            if primary and not primary.startswith(("127.", "169.254.")):
                ips.append(primary)
    except OSError:
        pass

    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith(("127.", "169.254.")) and ip not in ips:
                ips.append(ip)
    except OSError:
        pass

    if not ips:
        return ["127.0.0.1"]
    return sorted(ips, key=_ip_priority)


def build_connect_url(ip: str, port: int, pin: str | None) -> str:
    """Build the phone connection URL (including ?pin= for 1-tap QR pairing)."""
    base = f"http://{ip}:{port}/"
    if pin is not None:
        return f"{base}?pin={pin}"
    return base


def _clamp(value: Any, limit: float = MAX_DELTA) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return 0.0
    if num != num:  # NaN check
        return 0.0
    return max(-limit, min(limit, num))


@dataclass
class ServerState:
    controller: InputBackend
    pin: str | None = None
    active_clients: int = 0
    shutdown_token: str = field(default_factory=lambda: secrets.token_urlsafe(16))
    on_shutdown: Callable[[], None] | None = None
    _client_lock_needed: bool = field(default=False, repr=False)


def _handle_input_message(
    msg: dict[str, Any],
    controller: InputBackend,
    held_buttons: set[str],
) -> dict[str, Any] | None:
    """Dispatch a single validated touchpad input event to the backend."""
    msg_type = msg.get("t")

    if msg_type == "m":
        dx = _clamp(msg.get("x", 0))
        dy = _clamp(msg.get("y", 0))
        if dx != 0.0 or dy != 0.0:
            controller.move(dx, dy)
        return None

    if msg_type == "s":
        dx = _clamp(msg.get("x", 0), 50.0)
        dy = _clamp(msg.get("y", 0), 50.0)
        if dx != 0.0 or dy != 0.0:
            controller.scroll(dx, dy)
        return None

    if msg_type == "z":
        delta = _clamp(msg.get("d", 0), 20.0)
        if delta != 0.0:
            controller.zoom(delta)
        return None

    if msg_type == "c":
        button = str(msg.get("b", "left")).lower()
        action = str(msg.get("a", "tap")).lower()
        if button not in ("left", "right", "middle"):
            return None
        if action == "tap":
            controller.click(button, 1)
        elif action == "dbl":
            controller.click(button, 2)
        elif action == "down":
            held_buttons.add(button)
            controller.mouse_down(button)
        elif action == "up":
            held_buttons.discard(button)
            controller.mouse_up(button)
        return None

    if msg_type == "k":
        key = str(msg.get("key", "")).strip()
        raw_mods = msg.get("mods") or []
        mods = [str(m).strip() for m in raw_mods if isinstance(m, str) and m.strip()]
        if key:
            try:
                controller.send_key(key, mods)
            except ValueError:
                return {"t": "err", "msg": f"Unsupported key: {key}"}
        return None

    if msg_type == "txt":
        text = msg.get("v", "")
        if isinstance(text, str) and text:
            controller.type_text(text[:MAX_TEXT_LEN])
        return None

    if msg_type == "ping":
        return {"t": "pong", "ts": msg.get("ts")}

    return None


def create_app(
    controller: InputBackend | None = None,
    pin: str | None = None,
    port: int = DEFAULT_PORT,
    on_shutdown: Callable[[], None] | None = None,
) -> FastAPI:
    """Create the FastAPI touchpad application."""
    backend = controller or WindowsInputController()
    state = ServerState(controller=backend, pin=pin, on_shutdown=on_shutdown)

    app = FastAPI(title="Phone Touchpad", docs_url=None, redoc_url=None)
    app.state.touchpad = state

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/manifest.webmanifest")
    async def manifest() -> FileResponse:
        return FileResponse(
            STATIC_DIR / "manifest.webmanifest",
            media_type="application/manifest+json",
        )

    @app.get("/sw.js")
    async def service_worker() -> FileResponse:
        return FileResponse(
            STATIC_DIR / "sw.js",
            media_type="application/javascript",
        )

    @app.get("/api/info")
    async def info() -> dict[str, Any]:
        return {
            "name": "Phone Touchpad",
            "pin_required": state.pin is not None,
            "connected_clients": state.active_clients,
        }

    @app.post("/api/shutdown")
    async def api_shutdown(token: str = "") -> dict[str, bool]:
        if not token or not hmac.compare_digest(token, state.shutdown_token):
            raise HTTPException(status_code=403, detail="Invalid shutdown token")
        if state.on_shutdown is not None:
            state.on_shutdown()
        return {"ok": True}

    @app.get("/connect")
    async def connect_page() -> HTMLResponse:
        ips = get_lan_ips()
        urls = [f"http://{ip}:{port}" for ip in ips]
        qr_url = build_connect_url(ips[0], port, state.pin)
        qr_svg = qr_to_svg(qr_url, box_size=6, quiet=3)
        url_items = "".join(
            f"<li><code>{u}</code></li>" for u in urls
        )
        pin_html = (
            f"<p class='pin'>PIN: <strong>{state.pin}</strong></p>"
            if state.pin is not None
            else "<p class='pin'>PIN: <strong>Disabled</strong></p>"
        )
        html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phone Touchpad — Connect</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; background:#0d1117; color:#e6edf3;
           display:grid; place-items:center; min-height:100vh; margin:0; padding:24px; }}
    .card {{ max-width:520px; width:100%; background:#161b22; border:1px solid #30363d;
             border-radius:16px; padding:28px; box-shadow:0 16px 40px rgba(0,0,0,.45); }}
    h1 {{ margin:0 0 8px; font-size:1.5rem; }}
    p {{ color:#9da7b3; line-height:1.5; }}
    .qr-wrap {{ display:grid; place-items:center; margin:16px 0; }}
    .qr-wrap svg {{ border-radius:12px; padding:6px; background:#fff; }}
    ul {{ padding-left:20px; }}
    code {{ background:#0d1117; padding:6px 10px; border-radius:8px; font-size:1.05rem;
            color:#58a6ff; display:inline-block; margin:4px 0; }}
    .pin {{ background:#1f2937; padding:12px 16px; border-radius:10px; color:#f0f6fc; font-size:1.15rem; }}
    .meta {{ font-size:.9rem; color:#8b949e; margin-top:16px; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>Phone Touchpad Ready</h1>
    <p>Scan this QR code with your phone camera (same Wi-Fi) to connect &amp; pair automatically:</p>
    <div class="qr-wrap">{qr_svg}</div>
    <p>Or open one of these URLs manually:</p>
    <ul>{url_items}</ul>
    {pin_html}
    <p class="meta">Active phone connections: {state.active_clients}</p>
  </div>
</body>
</html>"""
        return HTMLResponse(html)

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        await websocket.accept()
        authenticated = state.pin is None

        query_pin = websocket.query_params.get("pin")
        if not authenticated and query_pin is not None and state.pin is not None:
            authenticated = hmac.compare_digest(query_pin, state.pin)

        hello_payload: dict[str, Any] = {"t": "hello", "auth": authenticated}
        if authenticated:
            hello_payload["shutdown_token"] = state.shutdown_token
        await websocket.send_json(hello_payload)

        held_buttons: set[str] = set()
        counted = False
        last_reported_error: str | None = None
        if authenticated:
            state.active_clients += 1
            counted = True

        try:
            while True:
                data = await websocket.receive_json()
                if not isinstance(data, dict):
                    continue

                if not authenticated:
                    if data.get("t") == "auth":
                        candidate = str(data.get("pin", "")).strip()
                        if state.pin is not None and hmac.compare_digest(candidate, state.pin):
                            authenticated = True
                            if not counted:
                                state.active_clients += 1
                                counted = True
                            await websocket.send_json(
                                {"t": "auth_ok", "shutdown_token": state.shutdown_token}
                            )
                        else:
                            await websocket.send_json({"t": "auth_err", "msg": "Invalid PIN"})
                    else:
                        await websocket.send_json({"t": "auth_req"})
                    continue

                if data.get("t") == "shutdown":
                    await websocket.send_json({"t": "bye"})
                    if state.on_shutdown is not None:
                        state.on_shutdown()
                    break

                reply = _handle_input_message(data, state.controller, held_buttons)
                if reply is not None:
                    await websocket.send_json(reply)
                else:
                    ctrl_err = getattr(state.controller, "last_error", None)
                    if ctrl_err and ctrl_err != last_reported_error:
                        last_reported_error = ctrl_err
                        await websocket.send_json({"t": "err", "msg": ctrl_err})
                    elif ctrl_err is None:
                        last_reported_error = None
        except WebSocketDisconnect:
            pass
        finally:
            for btn in list(held_buttons):
                try:
                    state.controller.mouse_up(btn)
                except Exception:
                    pass
            held_buttons.clear()
            if counted:
                state.active_clients = max(0, state.active_clients - 1)

    return app


def _print_banner(port: int, pin: str | None) -> None:
    ips = get_lan_ips()
    urls = [f"http://{ip}:{port}" for ip in ips]
    qr_target = build_connect_url(ips[0], port, pin)
    try:
        qr_text = qr_to_terminal(qr_target)
    except Exception:
        qr_text = ""

    try:
        from rich.console import Console
        from rich.panel import Panel

        console = Console()
        lines = [
            "[bold cyan]Scan this QR code with your phone camera (same Wi-Fi):[/]",
            *( [qr_text, ""] if qr_text else [] ),
            "[bold cyan]Or open one of these URLs in your phone browser:[/]",
            *[f"  [bold green]{url}[/]" for url in urls],
            "",
            f"[bold yellow]Pairing PIN:[/] [bold white]{pin}[/]"
            if pin is not None
            else "[bold yellow]Pairing PIN:[/] Disabled",
            f"[dim]Laptop status page: http://127.0.0.1:{port}/connect[/]",
            "[dim]Press Ctrl+C to stop.[/]",
        ]
        console.print(Panel("\n".join(lines), title="Phone Touchpad Server", border_style="cyan"))
    except Exception:
        print("=" * 56)
        print("Phone Touchpad Server")
        if qr_text:
            print(qr_text)
        for url in urls:
            print(f"  Phone URL : {url}")
        print(f"  PIN       : {pin if pin is not None else 'Disabled'}")
        print(f"  Local Info: http://127.0.0.1:{port}/connect")
        print("=" * 56)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Use your mobile phone as a laptop touchpad.")
    parser.add_argument("--host", default="0.0.0.0", help="Bind address (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"Port (default: {DEFAULT_PORT})")
    parser.add_argument("--pin", default=None, help="Custom pairing PIN (default: random 4-digit PIN)")
    parser.add_argument("--no-pin", action="store_true", help="Disable pairing PIN check")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    pin: str | None
    if args.no_pin:
        pin = None
    elif args.pin is not None:
        pin = args.pin
    else:
        pin = f"{secrets.randbelow(10000):04d}"

    uv_server: uvicorn.Server | None = None

    def trigger_shutdown() -> None:
        if uv_server is not None:
            uv_server.should_exit = True

    app = create_app(pin=pin, port=args.port, on_shutdown=trigger_shutdown)
    _print_banner(args.port, pin)
    config = uvicorn.Config(app, host=args.host, port=args.port, log_level="warning")
    uv_server = uvicorn.Server(config)
    uv_server.run()


if __name__ == "__main__":
    main(sys.argv[1:])
