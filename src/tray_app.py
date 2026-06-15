"""System-tray app for the Dhanesh assistant.

Shows an icon near the clock with a single on/off toggle, a 'Set API key' option,
and Quit. On first run (no key saved) it pops up a dialog to paste the Gemini key.
"""

import os
import sys

# In a windowed (no-console) build, stdout/stderr are None — redirect to a log file
# so print() never crashes and we have something to debug with.
if getattr(sys, "frozen", False) or sys.stdout is None:
    try:
        import paths

        _logf = open(paths.log_path(), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stderr = _logf
    except Exception:  # noqa: BLE001
        import io

        sys.stdout = sys.stderr = io.StringIO()
else:
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

import settings  # noqa: E402
from assistant import Assistant  # noqa: E402


def _make_image(active=True):
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ring = (80, 160, 255) if active else (110, 110, 120)
    d.ellipse((6, 6, 58, 58), fill=(20, 24, 33))
    d.ellipse((20, 16, 44, 40), fill=ring)          # head
    d.rectangle((28, 40, 36, 50), fill=ring)         # neck
    d.ellipse((16, 48, 48, 60), fill=ring)           # shoulders
    return img


def _ask_api_key(current=""):
    """Modal dialog to enter the Gemini API key. Returns the string or None."""
    import tkinter as tk
    from tkinter import simpledialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    key = simpledialog.askstring(
        "Dhanesh Assistant",
        "Paste your Google Gemini API key\n(get one free at aistudio.google.com/apikey):",
        initialvalue=current,
        parent=root,
    )
    root.destroy()
    return key


def main():
    from pystray import Icon, Menu, MenuItem

    # First run: make sure we have a key.
    if not settings.load_api_key():
        key = _ask_api_key()
        if key:
            settings.save_api_key(key)

    state = {"status": "Starting...", "icon": None}
    assistant = Assistant()

    def on_status(text):
        state["status"] = text
        icon = state["icon"]
        if icon is not None:
            icon.title = f"Dhanesh — {text}"
            icon.icon = _make_image(active=(text == "Listening"))
            icon.update_menu()

    assistant.on_status = on_status

    def do_toggle(icon, item):
        assistant.toggle()

    def is_listening(item):
        return assistant.enabled

    def do_set_key(icon, item):
        key = _ask_api_key(settings.load_api_key())
        if key:
            settings.save_api_key(key)
            assistant.reload_key()

    def do_quit(icon, item):
        assistant.stop()
        icon.stop()

    menu = Menu(
        MenuItem(lambda item: f"Status: {state['status']}", None, enabled=False),
        Menu.SEPARATOR,
        MenuItem("Listening", do_toggle, checked=is_listening),
        MenuItem("Set API key...", do_set_key),
        Menu.SEPARATOR,
        MenuItem("Quit", do_quit),
    )

    icon = Icon("DhaneshAssistant", _make_image(), "Dhanesh — Starting...", menu)
    state["icon"] = icon
    assistant.start()
    icon.run()


if __name__ == "__main__":
    main()
