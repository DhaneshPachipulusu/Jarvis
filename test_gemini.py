"""Live test of Gemini intent understanding using the key in .env.
Does NOT execute any actions — only prints what Gemini understood."""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

key = os.getenv("GEMINI_API_KEY", "").strip()
if not key or key == "your_api_key_here":
    sys.exit("No real GEMINI_API_KEY found in .env")
print(f"Key loaded: {key[:6]}...{key[-4:]} (len {len(key)})")

from brain import Brain  # noqa: E402

with open("config.json", encoding="utf-8") as f:
    config = json.load(f)

brain = Brain(api_key=key, model=config["gemini_model"])

# Deliberately use casual, non-exact phrasing to prove it's not keyword matching.
phrases = [
    "hey can you fire up vs code for me",
    "i wanna browse, open chrome using my dhanesh profile",
    "turn the volume down a bit",
    "set the screen brightness to 40 percent",
    "shut everything and lock my pc",
    "remind me in 10 minutes to drink water",
    "what's the tallest mountain in the world",
]
print("\n== Live Gemini parsing ==")
for p in phrases:
    intent = brain._ask_gemini(p)  # force the real API path
    print(f"  '{p}'\n     -> {intent}\n")

print("Gemini test complete.")
