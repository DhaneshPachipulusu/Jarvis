"""Text-to-speech output. Fully offline using the Windows SAPI5 voice engine."""

import pyttsx3


class Speaker:
    def __init__(self, rate: int = 175):
        self._engine = pyttsx3.init()
        self._engine.setProperty("rate", rate)

    def say(self, text: str) -> None:
        if not text:
            return
        print(f"🔊 {text}")
        self._engine.say(text)
        self._engine.runAndWait()
