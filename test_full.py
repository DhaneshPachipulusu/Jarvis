"""Tests the full-power upgrade: new parsing, Start-menu discovery, risk check,
YouTube lookup, weather, time/date. No destructive actions are executed."""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from brain import Brain  # noqa: E402
from actions import Actions  # noqa: E402
from system_actions import SystemControl  # noqa: E402

with open("config.json", encoding="utf-8") as f:
    config = json.load(f)

print("== Offline parsing of new commands ==")
brain = Brain(api_key="", model=config["gemini_model"])
for p in ["what time is it", "what's the date", "what's the weather in london",
          "show me the news", "play believer on youtube", "double click",
          "right click", "copy", "scroll down"]:
    print(f"  {p!r:32}-> {brain.understand(p)}")

print("\n== Start-menu app discovery ==")
actions = Actions(config)
idx = actions._scan_start_menu()
print(f"  found {len(idx)} installed-app shortcuts")
for probe in ["spotify", "word", "vlc", "notepad", "settings"]:
    hit = actions._find_start_menu_app(probe)
    print(f"  {probe!r:12}-> {os.path.basename(hit) if hit else 'not found'}")

print("\n== Risk check (full-power confirmation) ==")
for cmd in ["mkdir C:\\Users\\HP\\Desktop\\notes", "Remove-Item C:\\stuff -Recurse",
            "shutdown /s", "echo hello"]:
    print(f"  risky={actions.is_risky(cmd)!s:5}  {cmd}")

print("\n== Time / date (local) ==")
sc = SystemControl()
print("  ", sc.now_time())
print("  ", sc.today_date())

print("\n== Weather (live, wttr.in) ==")
print("  ", sc.weather("London"))

print("\n== YouTube first-result lookup (live) ==")
import re  # noqa: E402
import requests  # noqa: E402

try:
    r = requests.get("https://www.youtube.com/results?search_query=lofi",
                     timeout=8, headers={"User-Agent": "Mozilla/5.0"})
    ids = re.findall(r'"videoId":"([\w-]{11})"', r.text)
    print(f"  resolved first video id: {ids[0] if ids else 'none'}")
except Exception as e:  # noqa: BLE001
    print("  skipped:", e)

print("\nFull-power test complete.")
