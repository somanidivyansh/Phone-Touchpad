"""Desktop companion app for Phone Touchpad (QR pairing, Wi-Fi/USB modes, live status)."""

from __future__ import annotations

import argparse
import ctypes
import secrets
import socket
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

import uvicorn
from PIL import Image, ImageTk

from qr_gen import qr_to_pil
from server import DEFAULT_PORT, build_connect_url, create_app, get_lan_ips
from usb_adb import connect_usb_touchpad, find_adb

__version__ = "1.0.0"


class TouchpadDesktopApp:
    """Tkinter companion window managing the background touchpad server."""

    def __init__(self, port: int = DEFAULT_PORT, pin: str | None = None) -> None:
        self.port = port
        self.pin = pin
        self.mode = "wifi"
        self.ips = get_lan_ips()
        self.selected_ip = self.ips[0]

        self.fastapi_app = create_app(
            pin=self.pin,
            port=self.port,
            on_shutdown=self._request_shutdown,
        )
        self._uvicorn_server: uvicorn.Server | None = None
        self._server_thread: threading.Thread | None = None
        self._server_error: str | None = None
        self._qr_photo: ImageTk.PhotoImage | None = None
        self._icon_photo: ImageTk.PhotoImage | None = None
        self._showing_ctrl_error = False

        self.root = tk.Tk()
        self.root.title("Phone Touchpad")
        icon_path = Path(__file__).resolve().parent / "static" / "icon-192.png"
        if icon_path.exists():
            try:
                self._icon_photo = ImageTk.PhotoImage(Image.open(icon_path))
                self.root.iconphoto(True, self._icon_photo)
            except Exception:
                pass
        self.root.geometry("460x680")
        self.root.minsize(440, 630)
        self.root.configure(bg="#0b0f17")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.after(450, lambda: self.root.attributes("-topmost", False))

        self._build_ui()
        self._start_server()
        self._refresh_qr()
        self._poll_status()

    def _build_ui(self) -> None:
        bg = "#0b0f17"
        card = "#131a26"
        fg = "#eef2f8"
        muted = "#8b9bb4"
        accent = "#3b82f6"

        header = tk.Frame(self.root, bg=bg)
        header.pack(fill="x", padx=20, pady=(16, 8))

        tk.Label(
            header,
            text="Phone Touchpad",
            font=("Segoe UI", 18, "bold"),
            bg=bg,
            fg=fg,
        ).pack(side="left")

        self.status_lbl = tk.Label(
            header,
            text="● Starting…",
            font=("Segoe UI", 10, "bold"),
            bg=bg,
            fg="#f59e0b",
        )
        self.status_lbl.pack(side="right", pady=4)

        # Mode switch
        mode_frame = tk.Frame(self.root, bg=bg)
        mode_frame.pack(fill="x", padx=20, pady=(4, 10))

        self.btn_wifi = tk.Button(
            mode_frame,
            text="Wi-Fi / Hotspot",
            font=("Segoe UI", 10, "bold"),
            bg=accent,
            fg="#ffffff",
            activebackground="#2563eb",
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            pady=8,
            cursor="hand2",
            command=lambda: self._set_mode("wifi"),
        )
        self.btn_wifi.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.btn_usb = tk.Button(
            mode_frame,
            text="USB Cable (Android)",
            font=("Segoe UI", 10, "bold"),
            bg=card,
            fg=fg,
            activebackground="#1b2436",
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            pady=8,
            cursor="hand2",
            command=lambda: self._set_mode("usb"),
        )
        self.btn_usb.pack(side="left", fill="x", expand=True, padx=(4, 0))

        # QR Card
        qr_card = tk.Frame(self.root, bg=card, highlightbackground="#28344a", highlightthickness=1)
        qr_card.pack(fill="both", expand=True, padx=20, pady=4)

        self.qr_subtitle = tk.Label(
            qr_card,
            text="Scan with your phone camera to connect & pair",
            font=("Segoe UI", 10),
            bg=card,
            fg=muted,
            wraplength=360,
            justify="center",
        )
        self.qr_subtitle.pack(pady=(14, 8))

        self.qr_label = tk.Label(qr_card, bg="#ffffff", bd=0)
        self.qr_label.pack(pady=6)

        self.url_var = tk.StringVar()
        url_entry = tk.Entry(
            qr_card,
            textvariable=self.url_var,
            font=("Consolas", 10),
            bg="#0b0f17",
            fg="#60a5fa",
            readonlybackground="#0b0f17",
            relief="flat",
            justify="center",
            state="readonly",
        )
        url_entry.pack(fill="x", padx=20, pady=(10, 6), ipady=6)

        pin_row = tk.Frame(qr_card, bg=card)
        pin_row.pack(pady=(2, 10))
        self.pin_lbl = tk.Label(
            pin_row,
            text="",
            font=("Segoe UI", 12, "bold"),
            bg=card,
            fg=fg,
        )
        self.pin_lbl.pack(side="left", padx=(0, 10))

        tk.Button(
            pin_row,
            text="New PIN",
            font=("Segoe UI", 9),
            bg="#1b2436",
            fg=fg,
            relief="flat",
            padx=10,
            pady=3,
            cursor="hand2",
            command=self._regenerate_pin,
        ).pack(side="left")

        # Network / USB controls
        ctrl_frame = tk.Frame(self.root, bg=bg)
        ctrl_frame.pack(fill="x", padx=20, pady=(8, 4))

        self.ip_row = tk.Frame(ctrl_frame, bg=bg)
        self.ip_row.pack(fill="x", pady=4)
        tk.Label(self.ip_row, text="Network IP:", font=("Segoe UI", 9), bg=bg, fg=muted).pack(
            side="left", padx=(0, 8)
        )
        self.ip_combo = ttk.Combobox(self.ip_row, values=self.ips, state="readonly", width=18)
        self.ip_combo.set(self.selected_ip)
        self.ip_combo.bind("<<ComboboxSelected>>", self._on_ip_change)
        self.ip_combo.pack(side="left", fill="x", expand=True)

        tk.Button(
            self.ip_row,
            text="Refresh",
            font=("Segoe UI", 9),
            bg=card,
            fg=fg,
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2",
            command=self._refresh_ips,
        ).pack(side="left", padx=(6, 0))

        self.usb_row = tk.Frame(ctrl_frame, bg=bg)
        self.btn_usb_launch = tk.Button(
            self.usb_row,
            text="Connect & Open on Phone (USB)",
            font=("Segoe UI", 10, "bold"),
            bg="#22c55e",
            fg="#052e16",
            relief="flat",
            pady=8,
            cursor="hand2",
            command=self._connect_usb,
        )
        self.btn_usb_launch.pack(fill="x")
        self.usb_msg = tk.Label(
            self.usb_row,
            text="",
            font=("Segoe UI", 9),
            bg=bg,
            fg=muted,
            wraplength=380,
        )
        self.usb_msg.pack(pady=(4, 0))

        # Bottom utility buttons
        bottom = tk.Frame(self.root, bg=bg)
        bottom.pack(fill="x", padx=20, pady=(6, 16))

        tk.Button(
            bottom,
            text="Copy URL",
            font=("Segoe UI", 9, "bold"),
            bg=card,
            fg=fg,
            relief="flat",
            pady=8,
            cursor="hand2",
            command=self._copy_url,
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))

        tk.Button(
            bottom,
            text="Allow Firewall Port",
            font=("Segoe UI", 9, "bold"),
            bg=card,
            fg=fg,
            relief="flat",
            pady=8,
            cursor="hand2",
            command=self._allow_firewall,
        ).pack(side="left", fill="x", expand=True, padx=(4, 0))

    def _start_server(self) -> None:
        # Fail fast with a visible error if another Touchpad instance already owns the port.
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                probe.bind(("0.0.0.0", self.port))
        except OSError:
            self._server_error = (
                f"Port {self.port} is already in use by another app. "
                f"Close the other window or run with --port {self.port + 1}."
            )
            return

        config = uvicorn.Config(
            self.fastapi_app,
            host="0.0.0.0",
            port=self.port,
            log_level="warning",
        )
        self._uvicorn_server = uvicorn.Server(config)

        def _run() -> None:
            try:
                assert self._uvicorn_server is not None
                self._uvicorn_server.run()
            except Exception as exc:
                self._server_error = f"Server failed on port {self.port}: {exc}"

        self._server_thread = threading.Thread(target=_run, daemon=True)
        self._server_thread.start()

    def _current_qr_url(self) -> str:
        ip = "127.0.0.1" if self.mode == "usb" else self.selected_ip
        return build_connect_url(ip, self.port, self.pin)

    def _refresh_qr(self) -> None:
        url = self._current_qr_url()
        self.url_var.set(f"http://{('127.0.0.1' if self.mode == 'usb' else self.selected_ip)}:{self.port}")
        self.pin_lbl.config(
            text=f"PIN: {self.pin}" if self.pin is not None else "PIN: Disabled"
        )
        img = qr_to_pil(url, box_size=6, quiet=3)
        self._qr_photo = ImageTk.PhotoImage(img)
        self.qr_label.config(image=self._qr_photo)

    def _set_mode(self, mode: str) -> None:
        self.mode = mode
        if mode == "wifi":
            self.btn_wifi.config(bg="#3b82f6", fg="#ffffff")
            self.btn_usb.config(bg="#131a26", fg="#eef2f8")
            self.usb_row.pack_forget()
            self.ip_row.pack(fill="x", pady=4)
            if not self._showing_ctrl_error:
                self.qr_subtitle.config(
                    text="Scan with your phone camera (same Wi-Fi / hotspot)",
                    fg="#8b9bb4",
                )
        else:
            self.btn_usb.config(bg="#3b82f6", fg="#ffffff")
            self.btn_wifi.config(bg="#131a26", fg="#eef2f8")
            self.ip_row.pack_forget()
            self.usb_row.pack(fill="x", pady=4)
            if not self._showing_ctrl_error:
                self.qr_subtitle.config(
                    text="Plug Android phone via USB & click Connect below",
                    fg="#8b9bb4",
                )
            if not find_adb():
                self.usb_msg.config(text="ADB not detected. Install Android Platform Tools or use Wi-Fi.")
            else:
                self.usb_msg.config(text="ADB ready. Enable USB Debugging on phone, then click Connect.")
        self._refresh_qr()

    def _on_ip_change(self, _event=None) -> None:
        self.selected_ip = self.ip_combo.get()
        self._refresh_qr()

    def _refresh_ips(self) -> None:
        self.ips = get_lan_ips()
        self.ip_combo["values"] = self.ips
        if self.selected_ip not in self.ips:
            self.selected_ip = self.ips[0]
        self.ip_combo.set(self.selected_ip)
        self._refresh_qr()

    def _regenerate_pin(self) -> None:
        self.pin = f"{secrets.randbelow(10000):04d}"
        self.fastapi_app.state.touchpad.pin = self.pin
        self._refresh_qr()

    def _connect_usb(self) -> None:
        url = build_connect_url("127.0.0.1", self.port, self.pin)
        res = connect_usb_touchpad(self.port, url, launch_browser=True)
        self.usb_msg.config(text=res.message, fg="#22c55e" if res.ok else "#f59e0b")
        self._refresh_qr()

    def _copy_url(self) -> None:
        url = self._current_qr_url()
        self.root.clipboard_clear()
        self.root.clipboard_append(url)
        messagebox.showinfo("Copied", f"Copied connection link (with PIN) to clipboard:\n{url}")

    def _allow_firewall(self) -> None:
        ps_cmd = (
            f"Remove-NetFirewallRule -DisplayName 'Phone Touchpad {self.port}' -ErrorAction SilentlyContinue; "
            f"New-NetFirewallRule -DisplayName 'Phone Touchpad {self.port}' "
            f"-Direction Inbound -Protocol TCP -LocalPort {self.port} -Profile Any -Action Allow"
        )
        rc = ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            "powershell.exe",
            f'-NoProfile -Command "{ps_cmd}"',
            None,
            1,
        )
        if rc <= 32:
            messagebox.showwarning(
                "Firewall",
                "Could not launch elevated PowerShell. Allow Python in Windows Firewall if prompted.",
            )

    def _poll_status(self) -> None:
        ctrl_err = getattr(self.fastapi_app.state.touchpad.controller, "last_error", None)
        count = self.fastapi_app.state.touchpad.active_clients
        if self._server_error:
            self._showing_ctrl_error = True
            self.status_lbl.config(text="● Port In Use", fg="#ef4444")
            self.qr_subtitle.config(text=self._server_error, fg="#fca5a5")
        elif ctrl_err:
            self._showing_ctrl_error = True
            self.status_lbl.config(text="● Input Blocked", fg="#ef4444")
            self.qr_subtitle.config(text=ctrl_err, fg="#fca5a5")
        else:
            if self._showing_ctrl_error:
                self._showing_ctrl_error = False
                default_sub = (
                    "Scan with your phone camera (same Wi-Fi / hotspot)"
                    if self.mode == "wifi"
                    else "Plug Android phone via USB & click Connect below"
                )
                self.qr_subtitle.config(text=default_sub, fg="#8b9bb4")
            if count > 0:
                plural = "phone" if count == 1 else "phones"
                self.status_lbl.config(text=f"● Connected ({count} {plural})", fg="#22c55e")
            else:
                self.status_lbl.config(text="● Waiting for phone", fg="#f59e0b")
        self.root.after(600, self._poll_status)

    def _request_shutdown(self) -> None:
        if self._uvicorn_server is not None:
            self._uvicorn_server.should_exit = True
        try:
            self.root.after(0, self._on_close)
        except Exception:
            pass

    def _on_close(self) -> None:
        if self._uvicorn_server is not None:
            self._uvicorn_server.should_exit = True
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def run(self) -> None:
        self.root.mainloop()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Phone Touchpad desktop companion app.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--pin", default=None)
    parser.add_argument("--no-pin", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    pin = None if args.no_pin else (args.pin or f"{secrets.randbelow(10000):04d}")
    TouchpadDesktopApp(port=args.port, pin=pin).run()


if __name__ == "__main__":
    main(sys.argv[1:])
