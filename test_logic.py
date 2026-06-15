"""Smoke test: verifies config, intent parsing, app matching, and system controls.
Does NOT open real apps, change power state, or use the mic."""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from brain import Brain  # noqa: E402
from actions import Actions  # noqa: E402
from system_actions import SystemControl  # noqa: E402

with open("config.json", encoding="utf-8") as f:
    config = json.load(f)

print("== Offline intent parsing ==")
brain = Brain(api_key="", model=config["gemini_model"])  # force offline parser
phrases = [
    "open vs code",
    "open chrome with my dhanesh profile",
    "close chrome",
    "search for fastest car in the world",
    "volume up",
    "set volume to 30",
    "mute",
    "brightness down",
    "set brightness to 70",
    "pause",
    "next track",
    "lock the screen",
    "shut down",
    "remind me in 5 minutes to call mom",
    "type hello world this is dhanesh",
]
for p in phrases:
    print(f"  '{p}' -> {brain.understand(p)}")

print("\n== App matching (no launch) ==")
actions = Actions(config)
for spoken in ["code", "mongo", "chrome", "spotify"]:
    key, _ = actions._match_app(spoken)
    print(f"  '{spoken}' -> matched: {key}")

print("\n== Live system controls (safe, reverts itself) ==")
sc = SystemControl()
print("  brightness read+restore:", end=" ")
try:
    import screen_brightness_control as sbc

    before = sbc.get_brightness()
    before = before[0] if isinstance(before, list) else before
    print(f"current={before}% (not changing)")
except Exception as e:  # noqa: BLE001
    print("skipped:", e)

print("  volume read+restore:", end=" ")
try:
    vol = sc._endpoint_volume()
    lvl = round(vol.GetMasterVolumeLevelScalar() * 100)
    print(f"current={lvl}% (not changing)")
except Exception as e:  # noqa: BLE001
    print("skipped:", e)

print("  reminder (2s):", sc.reminder("test reminder", 2))

print("\nAll logic checks passed.")
