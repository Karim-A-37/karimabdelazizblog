import argparse
import ctypes
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import webview  # noqa: E402
import server  # noqa: E402


def apply_win32_polish(title: str, icon_path: Path):
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.windll.user32
        dwmapi = ctypes.windll.dwmapi
        hwnd = 0
        for _ in range(30):
            hwnd = user32.FindWindowW(None, title)
            if hwnd:
                break
            time.sleep(0.1)
        if not hwnd:
            return
        # Enable dark titlebar on Windows 10/11
        dark = ctypes.c_int(1)
        for attr in (20, 19):
            dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(dark), ctypes.sizeof(dark))
        # Set custom taskbar + titlebar icon (.ico)
        if icon_path.is_file():
            IMAGE_ICON = 1
            LR_LOADFROMFILE = 0x0010
            WM_SETICON = 0x0080
            h_big = user32.LoadImageW(0, str(icon_path), IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
            h_small = user32.LoadImageW(0, str(icon_path), IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
            if h_big:
                user32.SendMessageW(hwnd, WM_SETICON, 1, h_big)
            if h_small:
                user32.SendMessageW(hwnd, WM_SETICON, 0, h_small)
    except Exception:
        pass


def main():
    ap = argparse.ArgumentParser(description="Karim's Blog Control Center Desktop App")
    ap.add_argument("--smoke-test", action="store_true", help="Launch native window, verify DOM loads, and exit")
    args = ap.parse_args()

    srv, port, token = server.start_inprocess()
    url = f"http://127.0.0.1:{port}/?t={token}"
    title = "Karim's Blog Control Center"
    icon_path = ROOT / "ui" / "icon.ico"

    win = webview.create_window(
        title,
        url,
        width=1420,
        height=900,
        min_size=(1000, 660),
        background_color="#0b0f0d",
    )

    smoke_result = {"ok": False, "title": "", "cards": 0}

    def on_shown():
        threading.Thread(target=apply_win32_polish, args=(title, icon_path), daemon=True).start()
        if args.smoke_test:
            def run_smoke():
                try:
                    for _ in range(25):
                        time.sleep(0.25)
                        t = win.evaluate_js("document.title")
                        cards = win.evaluate_js("document.querySelectorAll('.card').length")
                        smoke_result["title"] = str(t or "")
                        smoke_result["cards"] = int(cards or 0)
                        if smoke_result["cards"] >= 8:
                            smoke_result["ok"] = True
                            break
                except Exception as e:
                    smoke_result["error"] = str(e)
                finally:
                    win.destroy()
            threading.Thread(target=run_smoke, daemon=True).start()

    win.events.shown += on_shown

    try:
        storage = str(ROOT / ".webview-data")
        webview.start(gui="edgechromium", private_mode=False, storage_path=storage)
    finally:
        srv.shutdown()

    if args.smoke_test:
        print("SMOKE:", smoke_result, flush=True)
        sys.exit(0 if smoke_result["ok"] else 1)


if __name__ == "__main__":
    main()
