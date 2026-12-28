"""Native Windows mouse and keyboard input injection using user32 SendInput."""

from __future__ import annotations

import ctypes
import threading
from collections.abc import Iterable
from ctypes import wintypes
from typing import Protocol


class InputBackend(Protocol):
    """Protocol for mouse/keyboard input backends (real Windows or mock for tests)."""

    def move(self, dx: float, dy: float) -> None: ...
    def mouse_down(self, button: str = "left") -> None: ...
    def mouse_up(self, button: str = "left") -> None: ...
    def click(self, button: str = "left", count: int = 1) -> None: ...
    def scroll(self, dx: float, dy: float) -> None: ...
    def zoom(self, delta: float) -> None: ...
    def type_text(self, text: str) -> None: ...
    def send_key(self, key: str, modifiers: Iterable[str] | None = None) -> None: ...


# Win32 SendInput constants
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x1000

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

WHEEL_DELTA = 120

BUTTON_FLAGS = {
    "left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
    "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
    "middle": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
}

VIRTUAL_KEYS = {
    "backspace": 0x08,
    "tab": 0x09,
    "enter": 0x0D,
    "return": 0x0D,
    "shift": 0x10,
    "ctrl": 0x11,
    "control": 0x11,
    "alt": 0x12,
    "pause": 0x13,
    "capslock": 0x14,
    "escape": 0x1B,
    "esc": 0x1B,
    "space": 0x20,
    "pageup": 0x21,
    "pagedown": 0x22,
    "end": 0x23,
    "home": 0x24,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "insert": 0x2D,
    "delete": 0x2E,
    "del": 0x2E,
    "win": 0x5B,
    "super": 0x5B,
    "meta": 0x5B,
    "f1": 0x70,
    "f2": 0x71,
    "f3": 0x72,
    "f4": 0x73,
    "f5": 0x74,
    "f6": 0x75,
    "f7": 0x76,
    "f8": 0x77,
    "f9": 0x78,
    "f10": 0x79,
    "f11": 0x7A,
    "f12": 0x7B,
    "browser_back": 0xA6,
    "browser_forward": 0xA7,
    "volume_mute": 0xAD,
    "volume_down": 0xAE,
    "volume_up": 0xAF,
    "media_next": 0xB0,
    "media_prev": 0xB1,
    "media_stop": 0xB2,
    "media_play_pause": 0xB3,
}

EXTENDED_KEYS = {
    0x21, 0x22, 0x23, 0x24,  # PageUp, PageDown, End, Home
    0x25, 0x26, 0x27, 0x28,  # Arrow keys
    0x2D, 0x2E,              # Insert, Delete
    0x5B,                    # Left Win
    0xA6, 0xA7, 0xAD, 0xAE, 0xAF, 0xB0, 0xB1, 0xB2, 0xB3,
}


ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", _INPUT_UNION),
    ]


def _make_mouse_input(dx: int = 0, dy: int = 0, data: int = 0, flags: int = 0) -> INPUT:
    # mouseData is DWORD (unsigned 32-bit), so mask signed wheel deltas cleanly.
    return INPUT(
        type=INPUT_MOUSE,
        union=_INPUT_UNION(
            mi=MOUSEINPUT(
                dx=dx,
                dy=dy,
                mouseData=data & 0xFFFFFFFF,
                dwFlags=flags,
                time=0,
                dwExtraInfo=0,
            )
        ),
    )


def _make_vk_input(vk: int, key_up: bool = False) -> INPUT:
    flags = 0
    if vk in EXTENDED_KEYS:
        flags |= KEYEVENTF_EXTENDEDKEY
    if key_up:
        flags |= KEYEVENTF_KEYUP
    return INPUT(
        type=INPUT_KEYBOARD,
        union=_INPUT_UNION(
            ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=flags, time=0, dwExtraInfo=0)
        ),
    )


def _make_unicode_input(code_unit: int, key_up: bool = False) -> INPUT:
    flags = KEYEVENTF_UNICODE | (KEYEVENTF_KEYUP if key_up else 0)
    return INPUT(
        type=INPUT_KEYBOARD,
        union=_INPUT_UNION(
            ki=KEYBDINPUT(wVk=0, wScan=code_unit, dwFlags=flags, time=0, dwExtraInfo=0)
        ),
    )


def resolve_vk(key: str) -> int | None:
    """Resolve a key name or single ASCII character to a Windows virtual-key code."""
    normalized = key.strip().lower()
    if normalized in VIRTUAL_KEYS:
        return VIRTUAL_KEYS[normalized]
    if len(normalized) == 1:
        ch = normalized
        if "a" <= ch <= "z":
            return ord(ch.upper())
        if "0" <= ch <= "9":
            return ord(ch)
    return None


class WindowsInputController:
    """Thread-safe Windows SendInput controller with sub-pixel remainder tracking."""

    def __init__(self) -> None:
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._user32.SendInput.argtypes = (
            wintypes.UINT,
            ctypes.POINTER(INPUT),
            ctypes.c_int,
        )
        self._user32.SendInput.restype = wintypes.UINT
        self._lock = threading.Lock()
        self._rem_x = 0.0
        self._rem_y = 0.0
        self._rem_scroll_x = 0.0
        self._rem_scroll_y = 0.0
        self._rem_zoom = 0.0
        self.last_error: str | None = None

    def _send(self, *inputs: INPUT) -> int:
        if not inputs:
            return 0
        arr = (INPUT * len(inputs))(*inputs)
        ctypes.set_last_error(0)
        sent = self._user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))
        if sent == 0:
            err = ctypes.get_last_error()
            if err == 5:
                self.last_error = (
                    "Windows blocked input (Error 5: Access Denied). "
                    "Launch start_touchpad.bat directly on your desktop (not from a sandboxed terminal)."
                )
            elif err != 0:
                self.last_error = f"SendInput failed (Win32 error {err})."
        else:
            self.last_error = None
        return sent

    def move(self, dx: float, dy: float) -> None:
        """Move cursor by relative delta, preserving sub-pixel remainders."""
        with self._lock:
            self._rem_x += dx
            self._rem_y += dy
            ix = int(self._rem_x)
            iy = int(self._rem_y)
            self._rem_x -= ix
            self._rem_y -= iy
            if ix != 0 or iy != 0:
                self._send(_make_mouse_input(dx=ix, dy=iy, flags=MOUSEEVENTF_MOVE))

    def mouse_down(self, button: str = "left") -> None:
        flags = BUTTON_FLAGS.get(button)
        if not flags:
            raise ValueError(f"Unsupported mouse button: {button}")
        with self._lock:
            self._send(_make_mouse_input(flags=flags[0]))

    def mouse_up(self, button: str = "left") -> None:
        flags = BUTTON_FLAGS.get(button)
        if not flags:
            raise ValueError(f"Unsupported mouse button: {button}")
        with self._lock:
            self._send(_make_mouse_input(flags=flags[1]))

    def click(self, button: str = "left", count: int = 1) -> None:
        flags = BUTTON_FLAGS.get(button)
        if not flags:
            raise ValueError(f"Unsupported mouse button: {button}")
        down_flag, up_flag = flags
        events: list[INPUT] = []
        for _ in range(max(1, count)):
            events.append(_make_mouse_input(flags=down_flag))
            events.append(_make_mouse_input(flags=up_flag))
        with self._lock:
            self._send(*events)

    def scroll(self, dx: float, dy: float) -> None:
        """Scroll vertically (dy) and horizontally (dx) in wheel units."""
        with self._lock:
            self._rem_scroll_x += dx * WHEEL_DELTA
            self._rem_scroll_y += dy * WHEEL_DELTA
            ix = int(self._rem_scroll_x)
            iy = int(self._rem_scroll_y)
            self._rem_scroll_x -= ix
            self._rem_scroll_y -= iy
            events: list[INPUT] = []
            if iy != 0:
                events.append(_make_mouse_input(data=iy, flags=MOUSEEVENTF_WHEEL))
            if ix != 0:
                events.append(_make_mouse_input(data=ix, flags=MOUSEEVENTF_HWHEEL))
            if events:
                self._send(*events)

    def zoom(self, delta: float) -> None:
        """Zoom via Ctrl + vertical mouse wheel."""
        with self._lock:
            self._rem_zoom += delta * WHEEL_DELTA
            iz = int(self._rem_zoom)
            self._rem_zoom -= iz
            if iz == 0:
                return
            vk_ctrl = VIRTUAL_KEYS["ctrl"]
            self._send(
                _make_vk_input(vk_ctrl, key_up=False),
                _make_mouse_input(data=iz, flags=MOUSEEVENTF_WHEEL),
                _make_vk_input(vk_ctrl, key_up=True),
            )

    def type_text(self, text: str) -> None:
        """Type arbitrary Unicode text (including newlines and UTF-16 surrogates)."""
        if not text:
            return
        events: list[INPUT] = []
        for ch in text:
            if ch == "\n":
                vk = VIRTUAL_KEYS["enter"]
                events.append(_make_vk_input(vk, key_up=False))
                events.append(_make_vk_input(vk, key_up=True))
            elif ch == "\b":
                vk = VIRTUAL_KEYS["backspace"]
                events.append(_make_vk_input(vk, key_up=False))
                events.append(_make_vk_input(vk, key_up=True))
            elif ch == "\t":
                vk = VIRTUAL_KEYS["tab"]
                events.append(_make_vk_input(vk, key_up=False))
                events.append(_make_vk_input(vk, key_up=True))
            else:
                encoded = ch.encode("utf-16-le")
                for i in range(0, len(encoded), 2):
                    code_unit = int.from_bytes(encoded[i : i + 2], "little")
                    events.append(_make_unicode_input(code_unit, key_up=False))
                    events.append(_make_unicode_input(code_unit, key_up=True))
        with self._lock:
            self._send(*events)

    def send_key(self, key: str, modifiers: Iterable[str] | None = None) -> None:
        """Press and release a named key or shortcut with optional modifiers."""
        mod_vks: list[int] = []
        for mod in modifiers or ():
            mvk = resolve_vk(mod)
            if mvk is None:
                raise ValueError(f"Unknown modifier key: {mod}")
            if mvk not in mod_vks:
                mod_vks.append(mvk)

        vk = resolve_vk(key)
        if vk is None:
            if len(key) == 1 and not mod_vks:
                self.type_text(key)
                return
            raise ValueError(f"Unknown key: {key}")

        events: list[INPUT] = [_make_vk_input(mvk, key_up=False) for mvk in mod_vks]
        events.append(_make_vk_input(vk, key_up=False))
        events.append(_make_vk_input(vk, key_up=True))
        events.extend(_make_vk_input(mvk, key_up=True) for mvk in reversed(mod_vks))

        with self._lock:
            self._send(*events)
