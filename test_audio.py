"""Tests the grammar wake-word recognizer and the Gemini audio command path."""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

with open("config.json", encoding="utf-8") as f:
    config = json.load(f)

# 1) Grammar wake-word recognizer builds for the configured words?
print("== Wake-word grammar recognizer ==")
from vosk import KaldiRecognizer, Model  # noqa: E402

model = Model(os.path.join("", config["vosk_model_path"]))
grammar = json.dumps([w.lower() for w in config["wake_words"]] + ["[unk]"])
try:
    KaldiRecognizer(model, 16000, grammar)
    print(f"  OK — grammar accepted for words: {config['wake_words']}")
except Exception as e:  # noqa: BLE001
    print(f"  FAILED: {e}")

# 2) Gemini audio path: synthesize speech -> WAV -> understand_audio.
print("\n== Gemini audio command path ==")
key = os.getenv("GEMINI_API_KEY", "").strip()
if not key or key == "your_api_key_here":
    print("  Skipped (no API key).")
    sys.exit(0)

import pyttsx3  # noqa: E402

wav_path = os.path.join(os.path.dirname(__file__), "_spoken_test.wav")
phrases = ["open vs code", "set the volume to twenty", "what is the capital of japan"]

from brain import Brain  # noqa: E402

brain = Brain(api_key=key, model=config["gemini_model"])

for phrase in phrases:
    engine = pyttsx3.init()
    engine.save_to_file(phrase, wav_path)
    engine.runAndWait()
    with open(wav_path, "rb") as f:
        wav_bytes = f.read()
    intent = brain.understand_audio(wav_bytes)
    print(f"  spoke '{phrase}' ({len(wav_bytes)} bytes) -> {intent}")

if os.path.exists(wav_path):
    os.remove(wav_path)
print("\nAudio path test complete.")
