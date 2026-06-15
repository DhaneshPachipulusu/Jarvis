"""Intent understanding. Turns free-form speech into a structured action.

Primary path: Google Gemini (needs internet + API key).
Fallback path: a simple offline keyword parser, so basic commands still work
without internet or if the API call fails.
"""

import json
import time

from google import genai
from google.genai import types

# Transient server-side errors worth retrying rather than giving up on.
_RETRYABLE = ("503", "UNAVAILABLE", "500", "429", "overloaded", "deadline", "timeout")

SYSTEM_INSTRUCTION = """You are the intent parser for a desktop voice assistant on Windows.
Convert the user's spoken request into a single JSON object. Do not add explanations.

Schema:
{
  "action": "open"|"close"|"search"|"volume"|"brightness"|"type"|"hotkey"|"press"|"scroll"|"mouse"|"media"|"youtube"|"time"|"date"|"weather"|"news"|"system"|"reminder"|"run"|"answer"|"quit",
  "target": "<app name, lowercase>",      // for open/close
  "query":  "<search text, question, text to type, reminder text, city, or song>",
  "direction": "up"|"down"|"mute"|"unmute"|"play"|"pause"|"next"|"previous"|"left"|"right",
  "level":  <integer 0-100>,              // absolute volume/brightness
  "keys":   ["ctrl","c"],                 // for hotkey: a keyboard combo
  "key":    "enter",                      // for press: a single key
  "count":  <integer>,                    // for press: how many times
  "amount": <integer>,                    // for scroll/mouse-move distance
  "mouse_action": "click"|"right_click"|"double_click"|"move",
  "submit": true|false,                   // for type: press Enter after typing (send/search)
  "command": "<a single Windows PowerShell command>",  // for action "run"
  "confirm": true|false,                  // set true for risky/destructive run commands
  "seconds": <integer>,                   // reminder delay, converted to seconds
  "profile": "<browser profile name>",    // optional, only when user names one
  "reply":  "<short friendly spoken confirmation>"
}

Rules:
- "open vs code", "launch mongo", "start chrome" -> action "open", target is the app.
- "close chrome", "quit notepad" -> action "close".
- "open chrome with my dhanesh profile" -> action "open", target "chrome", profile "dhanesh".
- "search for X", "google X" -> action "search", query "X" (opens a NEW browser tab).
- "search X here", "search this in chrome", "look up X in the browser", or a search meant
  for the window already open -> action "browser_search", query "X" (types into the focused
  browser's address bar and presses Enter — use this for the currently-open/incognito window).
- "type X and search", "type X and enter", "type X and send" (e.g. a WhatsApp message)
  -> action "type", query "X", submit true.
- "volume up/down", "mute", "set volume to 30" -> action "volume" with direction or level.
- "brightness up/down", "set brightness to 50" -> action "brightness" with direction or level.
- "type hello world", "write <text>" -> action "type", query is the exact text to type.
- Keyboard shortcuts in the focused window -> action "hotkey" with "keys" as a list:
  copy ["ctrl","c"], paste ["ctrl","v"], cut ["ctrl","x"], save ["ctrl","s"],
  undo ["ctrl","z"], redo ["ctrl","y"], select all ["ctrl","a"], find ["ctrl","f"],
  new tab ["ctrl","t"], close tab ["ctrl","w"], reopen tab ["ctrl","shift","t"],
  switch window ["alt","tab"], close window ["alt","f4"], refresh ["f5"],
  minimize ["win","down"], maximize ["win","up"], show desktop ["win","d"],
  take a screenshot / snip ["win","shift","s"], zoom in ["ctrl","+"], zoom out ["ctrl","-"].
- Single keys -> action "press" with "key" (enter, escape, tab, backspace, delete,
  up, down, left, right, home, end, "f5", etc.) and optional "count".
- "scroll up"/"scroll down" -> action "scroll" with direction.
- "play/pause/next/previous track", "play music" -> action "media" with direction.
- "lock the screen", "shut down", "restart", "sleep", "cancel shutdown" -> action "system",
  put the word (lock/shutdown/restart/sleep/cancel) in query.
- "remind me in 5 minutes to call mom" -> action "reminder", query "call mom", seconds 300.
- "click", "right click", "double click", "move the mouse left" -> action "mouse".
- "play <song> on youtube", "play <song>" -> action "youtube", query is the song.
- "what time is it" -> action "time". "what's the date / what day is it" -> action "date".
- "what's the weather [in <city>]" -> action "weather", query is the city (may be empty).
- "show me the news", "latest news" -> action "news".
- "stop listening", "goodbye", "quit assistant", "go to sleep" -> action "quit".
- ANYTHING ELSE that requires controlling Windows (creating files/folders, running a
  program by path, system tasks) -> action "run" with "command" as ONE PowerShell command.
  Set "confirm": true when the command deletes, formats, kills processes, or is otherwise
  destructive. Prefer a specific defined action above over "run" whenever one fits.
- A general question ("what's the weather", "who is X") -> action "answer", and put the
  spoken answer in "reply".
- Keep "reply" short and natural, like Siri.
- Known apps include: vs code, chrome, notepad, calculator, file explorer, mongo, mongo compass.
"""


class Brain:
    def __init__(self, api_key: str, model: str):
        self._model = model
        self._client = genai.Client(api_key=api_key) if api_key else None

    def has_ai(self) -> bool:
        return self._client is not None

    def _generate(self, contents, config, attempts: int = 3):
        """Call Gemini, retrying transient 5xx/429 server errors with backoff."""
        last = None
        for i in range(attempts):
            try:
                return self._client.models.generate_content(
                    model=self._model, contents=contents, config=config
                )
            except Exception as exc:  # noqa: BLE001
                last = exc
                if any(s in str(exc) for s in _RETRYABLE) and i < attempts - 1:
                    print(f"   ↻ Gemini busy, retrying ({i + 1})...")
                    time.sleep(0.8 * (i + 1))
                    continue
                raise
        raise last

    def understand_audio(self, wav_bytes: bytes):
        """Send recorded command audio straight to Gemini: transcribe + parse intent.

        Returns the intent dict, or None on failure so the caller can fall back to
        offline text recognition.
        """
        if self._client is None or not wav_bytes:
            return None
        try:
            audio = types.Part.from_bytes(data=wav_bytes, mime_type="audio/wav")
            resp = self._generate(
                ["The user's spoken command is in the attached audio. "
                 "Transcribe it and return the intent JSON.", audio],
                types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    response_mime_type="application/json",
                    temperature=0.2,
                ),
            )
            return json.loads(resp.text)
        except Exception as exc:  # noqa: BLE001
            print(f"⚠️  Gemini audio failed ({exc}); falling back to offline.")
            return None

    def is_affirmative(self, wav_bytes: bytes) -> bool:
        """Yes/no check on recorded audio. Defaults to False (cancel) when unsure."""
        if self._client is None or not wav_bytes:
            return False
        try:
            audio = types.Part.from_bytes(data=wav_bytes, mime_type="audio/wav")
            resp = self._generate(
                ['Did the user say yes / confirm / go ahead? '
                 'Return JSON {"yes": true} or {"yes": false}.', audio],
                types.GenerateContentConfig(
                    response_mime_type="application/json", temperature=0.0,
                ),
            )
            return bool(json.loads(resp.text).get("yes"))
        except Exception:  # noqa: BLE001
            return False

    def understand(self, text: str) -> dict:
        if self._client is not None:
            try:
                return self._ask_gemini(text)
            except Exception as exc:  # noqa: BLE001
                print(f"⚠️  Gemini failed ({exc}); using offline parser.")
        return self._offline_parse(text)

    def _ask_gemini(self, text: str) -> dict:
        resp = self._generate(
            text,
            types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
        return json.loads(resp.text)

    @staticmethod
    def _offline_parse(text: str) -> dict:
        import re

        if text in ("stop listening", "quit assistant", "exit assistant",
                    "goodbye", "go to sleep", "go away"):
            return {"action": "quit", "reply": "Goodbye."}
        # time / date / weather / news
        if "time" in text and ("what" in text or "tell" in text):
            return {"action": "time"}
        if ("date" in text or "what day" in text) and "update" not in text:
            return {"action": "date"}
        if "weather" in text:
            m = re.search(r"\bin ([a-z ]+)", text)
            return {"action": "weather", "query": m.group(1).strip() if m else ""}
        if "news" in text:
            return {"action": "news", "reply": "Opening the news."}
        # youtube
        if "youtube" in text or text.startswith("play "):
            song = re.sub(r"(play|on youtube|youtube)", "", text).strip()
            return {"action": "youtube", "query": song, "reply": f"Playing {song}."}
        # mouse
        if "double click" in text:
            return {"action": "mouse", "mouse_action": "double_click", "reply": "Done."}
        if "right click" in text:
            return {"action": "mouse", "mouse_action": "right_click", "reply": "Done."}
        if text.strip() == "click":
            return {"action": "mouse", "mouse_action": "click", "reply": "Done."}

        # volume
        if "volume" in text or "mute" in text:
            m = re.search(r"(\d{1,3})", text)
            if "unmute" in text:
                return {"action": "volume", "direction": "unmute", "reply": "Unmuting."}
            if "mute" in text:
                return {"action": "volume", "direction": "mute", "reply": "Muting."}
            if m:
                return {"action": "volume", "level": int(m.group(1)),
                        "reply": "Setting volume."}
            direction = "down" if "down" in text or "lower" in text else "up"
            return {"action": "volume", "direction": direction, "reply": "Volume " + direction}
        # brightness
        if "brightness" in text or "brighter" in text or "dimmer" in text or "dim" in text:
            m = re.search(r"(\d{1,3})", text)
            if m:
                return {"action": "brightness", "level": int(m.group(1)),
                        "reply": "Setting brightness."}
            direction = "down" if ("down" in text or "dim" in text) else "up"
            return {"action": "brightness", "direction": direction,
                    "reply": "Brightness " + direction}
        # media
        if any(k in text for k in ("pause", "next track", "previous track", "play music",
                                   "resume", "skip")):
            if "pause" in text:
                direction = "pause"
            elif "next" in text or "skip" in text:
                direction = "next"
            elif "previous" in text or "back" in text:
                direction = "previous"
            else:
                direction = "play"
            return {"action": "media", "direction": direction, "reply": "Okay."}
        # power
        if any(k in text for k in ("lock", "shut down", "shutdown", "restart", "reboot",
                                   "sleep", "cancel shutdown")):
            return {"action": "system", "query": text, "reply": "Okay."}
        # reminder
        if "remind" in text:
            m = re.search(r"(\d+)\s*(second|minute|hour)", text)
            seconds = 60
            if m:
                n = int(m.group(1))
                unit = m.group(2)
                seconds = n * (1 if "second" in unit else 60 if "minute" in unit else 3600)
            what = re.sub(r".*remind me( in \d+ \w+)?( to )?", "", text).strip() or "your reminder"
            return {"action": "reminder", "query": what, "seconds": seconds,
                    "reply": "Reminder set."}
        # keyboard shortcuts
        hotkeys = {
            "copy": ["ctrl", "c"], "paste": ["ctrl", "v"], "cut": ["ctrl", "x"],
            "save": ["ctrl", "s"], "undo": ["ctrl", "z"], "redo": ["ctrl", "y"],
            "select all": ["ctrl", "a"], "new tab": ["ctrl", "t"],
            "close tab": ["ctrl", "w"], "switch window": ["alt", "tab"],
            "close window": ["alt", "f4"], "screenshot": ["win", "shift", "s"],
            "minimize": ["win", "down"], "maximize": ["win", "up"],
            "show desktop": ["win", "d"], "refresh": ["f5"],
        }
        for phrase, keys in hotkeys.items():
            if phrase in text:
                return {"action": "hotkey", "keys": keys, "reply": "Done."}
        # scroll
        if "scroll" in text:
            direction = "up" if "up" in text else "down"
            return {"action": "scroll", "direction": direction, "reply": "Scrolling."}
        # single key press
        if text.startswith("press "):
            return {"action": "press", "key": text.split(" ", 1)[1].strip(),
                    "reply": "Done."}
        # search inside the already-open browser window
        if ("search" in text or "look up" in text) and any(
            k in text for k in ("here", "in chrome", "in the browser", "in browser")
        ):
            q = re.sub(r"(search for|search|look up|here|in chrome|in the browser|in browser)",
                       "", text).strip()
            return {"action": "browser_search", "query": q, "reply": f"Searching {q}."}
        # type / dictate (optionally submit with Enter)
        if text.startswith("type ") or text.startswith("write "):
            payload = text.split(" ", 1)[1] if " " in text else ""
            submit = False
            m = re.search(r"(.*?)\s+and\s+(search|enter|send|submit|go)\s*$", payload)
            if m:
                payload, submit = m.group(1).strip(), True
            return {"action": "type", "query": payload, "submit": submit,
                    "reply": "Done." if submit else "Typing."}

        if any(k in text for k in ("close", "quit", "exit", "kill")):
            target = text
            for k in ("close", "quit", "exit", "kill"):
                target = target.replace(k, "")
            return {"action": "close", "target": target.strip(),
                    "reply": f"Closing {target.strip()}"}
        if any(k in text for k in ("open", "launch", "start", "run")):
            target = text
            for k in ("open", "launch", "start", "run", "please"):
                target = target.replace(k, "")
            target = target.strip()
            profile = "dhanesh" if "dhanesh" in target else ""
            return {"action": "open", "target": target, "profile": profile,
                    "reply": f"Opening {target}"}
        if "search" in text or "google" in text:
            q = text.replace("search for", "").replace("search", "").replace("google", "").strip()
            return {"action": "search", "query": q, "reply": f"Searching for {q}"}
        return {"action": "answer", "query": text,
                "reply": "Sorry, I didn't catch that."}
