"""Microphone capture + speech handling.

Wake word: a grammar-constrained Vosk recognizer (offline) that only listens for
the configured wake words — this makes detection far more reliable than free
dictation.

Command: recorded as audio and (preferably) sent to Gemini's multimodal model for
accurate transcription + understanding. A Vosk text fallback is kept for offline use.
"""

import audioop
import io
import json
import queue
import sys
import time
import wave

import sounddevice as sd
from vosk import KaldiRecognizer, Model


class Listener:
    def __init__(self, model_path: str, wake_words, samplerate: int = 16000):
        self._wake_words = [w.lower() for w in wake_words]
        self._samplerate = samplerate
        self._audio_q: queue.Queue = queue.Queue()

        try:
            self._model = Model(model_path)
        except Exception as exc:  # noqa: BLE001
            sys.exit(
                f"Could not load Vosk model at '{model_path}'.\n"
                f"Run 'python setup_model.py' first to download it.\n({exc})"
            )

        self._wake_rec = self._make_wake_recognizer()
        self._cmd_rec = None  # lazily created full recognizer for offline fallback

        self._stream = sd.RawInputStream(
            samplerate=samplerate,
            blocksize=8000,
            dtype="int16",
            channels=1,
            callback=self._callback,
        )
        self._stream.start()

    # ---- setup ---------------------------------------------------------------

    def _make_wake_recognizer(self) -> KaldiRecognizer:
        """A recognizer constrained to the wake-word vocabulary for reliability."""
        try:
            grammar = json.dumps(self._wake_words + ["[unk]"])
            return KaldiRecognizer(self._model, self._samplerate, grammar)
        except Exception:  # noqa: BLE001 - word not in model vocab, etc.
            return KaldiRecognizer(self._model, self._samplerate)

    def _callback(self, indata, frames, time_info, status):  # noqa: ANN001
        if status:
            print(status, file=sys.stderr)
        self._audio_q.put(bytes(indata))

    def _drain(self) -> None:
        with self._audio_q.mutex:
            self._audio_q.queue.clear()

    # ---- wake word -----------------------------------------------------------

    def wait_for_wake_word(self, is_active=None):
        """Block until a wake word is heard. Returns the phrase, or None if `is_active`
        becomes False (used by the tray toggle to pause listening)."""
        print("👂 Listening for wake word...")
        self._drain()
        self._wake_rec.Reset()
        while True:
            if is_active is not None and not is_active():
                return None
            try:
                data = self._audio_q.get(timeout=0.3)
            except queue.Empty:
                continue
            if self._wake_rec.AcceptWaveform(data):
                text = json.loads(self._wake_rec.Result()).get("text", "").strip().lower()
                if not text:
                    continue
                if any(w in text for w in self._wake_words):
                    return text
                if text not in ("[unk]", "the", "a", "huh"):
                    print(f'   🔎 heard: "{text}"')

    # ---- command as audio (for Gemini multimodal) ----------------------------

    def record_command_wav(self, max_seconds: float = 6.0,
                           silence_seconds: float = 1.3) -> bytes:
        """Record one spoken command and return it as in-memory WAV bytes."""
        print("🎙️  Listening for command...")
        self._drain()
        frames = bytearray()
        start = time.time()
        heard_voice = False
        last_voice = start
        while time.time() - start < max_seconds:
            try:
                data = self._audio_q.get(timeout=0.5)
            except queue.Empty:
                continue
            frames.extend(data)
            if self._is_speech(data):
                heard_voice = True
                last_voice = time.time()
            elif heard_voice and (time.time() - last_voice) > silence_seconds:
                break  # natural end of the sentence
        return self._to_wav(bytes(frames))

    @staticmethod
    def _is_speech(data: bytes, threshold: int = 400) -> bool:
        try:
            return audioop.rms(data, 2) > threshold
        except Exception:  # noqa: BLE001
            return False

    def _to_wav(self, raw: bytes) -> bytes:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(self._samplerate)
            wf.writeframes(raw)
        return buf.getvalue()

    # ---- command as text (offline fallback) ----------------------------------

    def listen_command(self, timeout: float = 8.0) -> str:
        print("🎙️  Listening for command (offline)...")
        if self._cmd_rec is None:
            self._cmd_rec = KaldiRecognizer(self._model, self._samplerate)
        self._drain()
        self._cmd_rec.Reset()
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                data = self._audio_q.get(timeout=0.5)
            except queue.Empty:
                continue
            if self._cmd_rec.AcceptWaveform(data):
                text = json.loads(self._cmd_rec.Result()).get("text", "").strip().lower()
                if text:
                    return text
        return json.loads(self._cmd_rec.FinalResult()).get("text", "").strip().lower()
