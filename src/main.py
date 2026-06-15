"""Console runner for development — runs the assistant with no tray icon.
For the packaged/tray version, use tray_app.py."""

import sys
import time

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

import settings  # noqa: E402
from assistant import Assistant  # noqa: E402


def main():
    if not settings.load_api_key():
        print("⚠️  No GEMINI_API_KEY set — running with the offline parser only.")

    assistant = Assistant(on_status=lambda s: print(f"[{s}]"))
    assistant.start()
    try:
        while assistant.is_alive():
            time.sleep(0.4)
    except KeyboardInterrupt:
        print("\n👋 Stopping.")
        assistant.stop()
        time.sleep(0.5)


if __name__ == "__main__":
    main()
