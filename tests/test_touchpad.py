"""Tests for win_input and server WebSocket/HTTP touchpad functionality."""

from __future__ import annotations

import sys
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import qr_gen
import server
import usb_adb
import win_input


@dataclass
class RecordingController:
    events: list[tuple] = field(default_factory=list)

    def move(self, dx: float, dy: float) -> None:
        self.events.append(("move", dx, dy))

    def mouse_down(self, button: str = "left") -> None:
        self.events.append(("mouse_down", button))

    def mouse_up(self, button: str = "left") -> None:
        self.events.append(("mouse_up", button))

    def click(self, button: str = "left", count: int = 1) -> None:
        self.events.append(("click", button, count))

    def scroll(self, dx: float, dy: float) -> None:
        self.events.append(("scroll", dx, dy))

    def zoom(self, delta: float) -> None:
        self.events.append(("zoom", delta))

    def type_text(self, text: str) -> None:
        self.events.append(("type_text", text))

    def send_key(self, key: str, modifiers: Iterable[str] | None = None) -> None:
        if key == "bad_key_name":
            raise ValueError("Unknown key")
        self.events.append(("send_key", key, list(modifiers or ())))


def test_windows_controller_subpixel_and_structs(monkeypatch) -> None:
    ctrl = win_input.WindowsInputController()
    captured: list[win_input.INPUT] = []

    def fake_send(*inputs: win_input.INPUT) -> int:
        captured.extend(inputs)
        return len(inputs)

    monkeypatch.setattr(ctrl, "_send", fake_send)

    # Sub-pixel accumulation: 0.4 + 0.4 = 0.8 (no move), + 0.4 = 1.2 (moves 1, keeps 0.2)
    ctrl.move(0.4, -0.4)
    assert len(captured) == 0
    ctrl.move(0.4, -0.4)
    assert len(captured) == 0
    ctrl.move(0.4, -0.4)
    assert len(captured) == 1
    assert captured[0].type == win_input.INPUT_MOUSE
    assert captured[0].union.mi.dx == 1
    assert captured[0].union.mi.dy == -1

    captured.clear()
    ctrl.zoom(1.0)
    assert len(captured) == 3
    assert captured[0].union.ki.wVk == win_input.VIRTUAL_KEYS["ctrl"]
    assert captured[1].union.mi.dwFlags == win_input.MOUSEEVENTF_WHEEL
    assert captured[2].union.ki.dwFlags & win_input.KEYEVENTF_KEYUP

    captured.clear()
    ctrl.type_text("A\n😀")
    # 'A' (2 events) + '\n' (2 events) + surrogate pair emoji (4 events)
    assert len(captured) == 8


def test_resolve_vk() -> None:
    assert win_input.resolve_vk("ctrl") == 0x11
    assert win_input.resolve_vk("Enter") == 0x0D
    assert win_input.resolve_vk("a") == ord("A")
    assert win_input.resolve_vk("5") == ord("5")
    assert win_input.resolve_vk("nonexistent_key") is None


def test_http_endpoints() -> None:
    backend = RecordingController()
    app = server.create_app(controller=backend, pin="4321", port=8765)
    client = TestClient(app)

    res = client.get("/")
    assert res.status_code == 200
    assert "Full-Screen Touchpad" in res.text
    assert "btnInvert" in res.text

    info = client.get("/api/info")
    assert info.status_code == 200
    assert info.json()["pin_required"] is True

    connect_res = client.get("/connect")
    assert connect_res.status_code == 200
    assert "4321" in connect_res.text
    assert "<svg" in connect_res.text

    manifest_res = client.get("/manifest.webmanifest")
    assert manifest_res.status_code == 200
    assert "Phone Touchpad" in manifest_res.text
    assert manifest_res.json()["orientation"] == "landscape"

    sw_res = client.get("/sw.js")
    assert sw_res.status_code == 200

    icon_res = client.get("/static/icon-192.png")
    assert icon_res.status_code == 200

    js_res = client.get("/static/app.js")
    assert js_res.status_code == 200


def test_qr_generation_decodes_cleanly() -> None:
    detector = cv2.QRCodeDetector()
    for payload in (
        "http://192.0.2.10:8765/?pin=4821",
        "http://127.0.0.1:8765/?pin=0000",
    ):
        pil_img = qr_gen.qr_to_pil(payload, box_size=6, quiet=4)
        decoded, _, _ = detector.detectAndDecode(np.array(pil_img))
        assert decoded == payload

    svg = qr_gen.qr_to_svg("http://192.0.2.10:8765/?pin=4821")
    assert svg.startswith("<svg") and "<rect" in svg
    term = qr_gen.qr_to_terminal("http://192.0.2.10:8765/?pin=4821")
    assert "\n" in term


def test_usb_adb_helpers(monkeypatch) -> None:
    ready, unauth = usb_adb.parse_adb_devices(
        "List of devices attached\nABC123\tdevice\nXYZ999\tunauthorized\n"
    )
    assert ready == ["ABC123"]
    assert unauth == ["XYZ999"]

    calls: list[tuple[str, ...]] = []

    class FakeProc:
        def __init__(self, stdout: str = "", returncode: int = 0) -> None:
            self.stdout = stdout
            self.stderr = ""
            self.returncode = returncode

    def fake_run_adb(adb_path: str, *args: str) -> FakeProc:
        calls.append(args)
        if args == ("devices",):
            return FakeProc("List of devices attached\nPIXEL8\tdevice\n")
        return FakeProc()

    monkeypatch.setattr(usb_adb, "find_adb", lambda: "adb.exe")
    monkeypatch.setattr(usb_adb, "_run_adb", fake_run_adb)

    res = usb_adb.connect_usb_touchpad(8765, "http://127.0.0.1:8765/?pin=1234", launch_browser=True)
    assert res.ok is True
    assert res.devices == ["PIXEL8"]
    assert ("reverse", "tcp:8765", "tcp:8765") in calls
    assert any(c[:3] == ("shell", "am", "start") for c in calls)


def test_websocket_pin_auth_and_input_flow() -> None:
    backend = RecordingController()
    app = server.create_app(controller=backend, pin="9012", port=8765)
    client = TestClient(app)

    with client.websocket_connect("/ws") as ws:
        hello = ws.receive_json()
        assert hello == {"t": "hello", "auth": False}

        # Input before auth is blocked
        ws.send_json({"t": "m", "x": 10, "y": 5})
        assert ws.receive_json() == {"t": "auth_req"}
        assert backend.events == []

        # Wrong PIN
        ws.send_json({"t": "auth", "pin": "0000"})
        assert ws.receive_json()["t"] == "auth_err"

        # Correct PIN
        ws.send_json({"t": "auth", "pin": "9012"})
        auth_msg = ws.receive_json()
        assert auth_msg["t"] == "auth_ok"
        assert "shutdown_token" in auth_msg

        ws.send_json({"t": "m", "x": 12.5, "y": -4.0})
        ws.send_json({"t": "s", "x": 0.0, "y": -1.5})
        ws.send_json({"t": "z", "d": 0.5})
        ws.send_json({"t": "c", "b": "right", "a": "tap"})
        ws.send_json({"t": "k", "key": "c", "mods": ["ctrl"]})
        ws.send_json({"t": "txt", "v": "hello"})
        ws.send_json({"t": "ping", "ts": 12345})
        assert ws.receive_json() == {"t": "pong", "ts": 12345}

    assert backend.events == [
        ("move", 12.5, -4.0),
        ("scroll", 0.0, -1.5),
        ("zoom", 0.5),
        ("click", "right", 1),
        ("send_key", "c", ["ctrl"]),
        ("type_text", "hello"),
    ]


def test_held_button_released_on_disconnect_and_clamping() -> None:
    backend = RecordingController()
    app = server.create_app(controller=backend, pin="1111", port=8765)
    client = TestClient(app)

    with client.websocket_connect("/ws?pin=1111") as ws:
        hello = ws.receive_json()
        assert hello["t"] == "hello" and hello["auth"] is True
        assert "shutdown_token" in hello
        ws.send_json({"t": "c", "b": "left", "a": "down"})
        ws.send_json({"t": "m", "x": 99999, "y": "nan"})
        ws.send_json({"t": "k", "key": "bad_key_name"})
        err = ws.receive_json()
        assert err["t"] == "err"

    # Left button must be released automatically when socket closes mid-drag
    assert ("mouse_down", "left") in backend.events
    assert ("move", 500.0, 0.0) in backend.events
    assert backend.events[-1] == ("mouse_up", "left")


def test_shutdown_via_ws_and_http() -> None:
    backend = RecordingController()
    shutdown_calls: list[str] = []
    app = server.create_app(
        controller=backend,
        pin="2468",
        port=8765,
        on_shutdown=lambda: shutdown_calls.append("called"),
    )
    client = TestClient(app)

    # Unauthenticated shutdown attempt must be rejected
    bad = client.post("/api/shutdown?token=wrong")
    assert bad.status_code == 403
    assert shutdown_calls == []

    with client.websocket_connect("/ws?pin=2468") as ws:
        hello = ws.receive_json()
        token = hello["shutdown_token"]

        ok = client.post(f"/api/shutdown?token={token}")
        assert ok.status_code == 200
        assert len(shutdown_calls) == 1

        ws.send_json({"t": "shutdown"})
        assert ws.receive_json() == {"t": "bye"}
        assert len(shutdown_calls) == 2


def test_controller_last_error_surfaces_to_ws() -> None:
    backend = RecordingController()
    backend.last_error = "Windows blocked input (Error 5: Access Denied)."
    app = server.create_app(controller=backend, pin="5555", port=8765)
    client = TestClient(app)

    with client.websocket_connect("/ws?pin=5555") as ws:
        assert ws.receive_json()["t"] == "hello"
        ws.send_json({"t": "m", "x": 5, "y": 5})
        err_msg = ws.receive_json()
        assert err_msg["t"] == "err"
        assert "Access Denied" in err_msg["msg"]


def test_ip_priority_prefers_wifi_over_vpn() -> None:
    ranked = sorted(
        ["172.16.0.2", "192.168.1.42", "10.0.0.5"],
        key=server._ip_priority,
    )
    assert ranked[0] == "192.168.1.42"
    assert ranked[1] == "10.0.0.5"
    assert ranked[2] == "172.16.0.2"
