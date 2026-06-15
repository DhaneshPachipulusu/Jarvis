"""System-level controls: volume, brightness, typing, media keys, power, reminders."""

import subprocess
import threading
import time
from ctypes import POINTER, cast

import pyautogui

pyautogui.FAILSAFE = False


class SystemControl:
    # ---- volume --------------------------------------------------------------

    @staticmethod
    def _endpoint_volume():
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

        speakers = AudioUtilities.GetSpeakers()
        interface = speakers.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        return cast(interface, POINTER(IAudioEndpointVolume))

    def volume(self, direction: str = "", level=None) -> str:
        try:
            vol = self._endpoint_volume()
            if level is not None:
                level = max(0, min(100, int(level)))
                vol.SetMasterVolumeLevelScalar(level / 100, None)
                return f"Volume set to {level} percent."
            if direction in ("mute", "silence"):
                vol.SetMute(1, None)
                return "Muted."
            if direction in ("unmute",):
                vol.SetMute(0, None)
                return "Unmuted."
            current = vol.GetMasterVolumeLevelScalar()
            step = 0.1 if direction == "up" else -0.1
            new = max(0.0, min(1.0, current + step))
            vol.SetMasterVolumeLevelScalar(new, None)
            return f"Volume {direction}, now {round(new * 100)} percent."
        except Exception as exc:  # noqa: BLE001
            return f"Couldn't change the volume: {exc}"

    # ---- brightness ----------------------------------------------------------

    def brightness(self, direction: str = "", level=None) -> str:
        try:
            import screen_brightness_control as sbc

            if level is not None:
                level = max(0, min(100, int(level)))
                sbc.set_brightness(level)
                return f"Brightness set to {level} percent."
            current = sbc.get_brightness()
            current = current[0] if isinstance(current, list) else current
            step = 15 if direction == "up" else -15
            new = max(0, min(100, current + step))
            sbc.set_brightness(new)
            return f"Brightness {direction}, now {new} percent."
        except Exception as exc:  # noqa: BLE001
            return f"Couldn't change brightness: {exc}"

    # ---- typing / dictation --------------------------------------------------

    @staticmethod
    def type_text(text: str, submit: bool = False) -> str:
        if not text:
            return "There was nothing to type."
        pyautogui.write(text, interval=0.02)
        if submit:
            pyautogui.press("enter")
            return "Done."
        return "Typed it."

    @staticmethod
    def browser_search(query: str) -> str:
        """Search inside the browser window that's already focused (incognito included).

        Ctrl+L jumps to the address bar no matter where focus is, then we type + Enter.
        """
        if not query:
            return "What should I search for?"
        pyautogui.hotkey("ctrl", "l")
        time.sleep(0.25)
        pyautogui.write(query, interval=0.02)
        pyautogui.press("enter")
        return f"Searching for {query}."

    # ---- keyboard shortcuts / keys (works in the focused window) -------------

    @staticmethod
    def hotkey(keys) -> str:
        """Press a key combo, e.g. ['ctrl','c'] for copy, ['win','shift','s'] for snip."""
        keys = [str(k).lower().strip() for k in (keys or []) if str(k).strip()]
        if not keys:
            return "I didn't catch which keys to press."
        pyautogui.hotkey(*keys)
        return "Done."

    @staticmethod
    def press(key: str, count=1) -> str:
        """Press a single key one or more times, e.g. enter, tab, escape, down."""
        if not key:
            return "I didn't catch which key to press."
        try:
            count = max(1, int(count))
        except (TypeError, ValueError):
            count = 1
        pyautogui.press(str(key).lower().strip(), presses=count, interval=0.05)
        return "Done."

    @staticmethod
    def scroll(direction: str = "down", amount=600) -> str:
        try:
            amount = abs(int(amount))
        except (TypeError, ValueError):
            amount = 600
        pyautogui.scroll(amount if direction == "up" else -amount)
        return f"Scrolling {direction}."

    # ---- media ---------------------------------------------------------------

    @staticmethod
    def media(direction: str = "play") -> str:
        key = {
            "play": "playpause",
            "pause": "playpause",
            "next": "nexttrack",
            "previous": "prevtrack",
            "prev": "prevtrack",
        }.get(direction, "playpause")
        pyautogui.press(key)
        return f"Media {direction}."

    # ---- mouse ---------------------------------------------------------------

    @staticmethod
    def mouse(mouse_action: str = "click", direction: str = "", amount=120) -> str:
        mouse_action = (mouse_action or "click").lower().replace(" ", "_")
        try:
            amount = abs(int(amount))
        except (TypeError, ValueError):
            amount = 120
        if mouse_action in ("click", "left_click"):
            pyautogui.click()
            return "Clicked."
        if mouse_action in ("right_click", "rightclick"):
            pyautogui.rightClick()
            return "Right clicked."
        if mouse_action in ("double_click", "doubleclick"):
            pyautogui.doubleClick()
            return "Double clicked."
        if mouse_action == "move":
            dx, dy = {"up": (0, -amount), "down": (0, amount),
                      "left": (-amount, 0), "right": (amount, 0)}.get(direction, (0, 0))
            pyautogui.moveRel(dx, dy, duration=0.2)
            return f"Moving the mouse {direction}." if (dx or dy) else "Where to?"
        return "I'm not sure what to do with the mouse."

    # ---- time / date / weather ----------------------------------------------

    @staticmethod
    def now_time() -> str:
        from datetime import datetime

        return datetime.now().strftime("It's %#I:%M %p.")

    @staticmethod
    def today_date() -> str:
        from datetime import datetime

        return datetime.now().strftime("Today is %A, %B %d, %Y.")

    @staticmethod
    def weather(city: str = "") -> str:
        import requests

        try:
            loc = (city or "").strip().replace(" ", "+")
            r = requests.get(f"https://wttr.in/{loc}?format=%C+%t",
                             timeout=8, headers={"User-Agent": "curl"})
            text = r.text.strip()
            if r.ok and text and "Unknown" not in text and "Sorry" not in text:
                where = f"in {city}" if city else "right now"
                return f"It's {text} {where}."
            return "I couldn't find the weather for that place."
        except Exception:  # noqa: BLE001
            return "I couldn't reach the weather service."

    # ---- run an arbitrary command (full-power mode) --------------------------

    @staticmethod
    def run_command(command: str) -> str:
        if not command:
            return "There was no command to run."
        try:
            subprocess.Popen(["powershell", "-NoProfile", "-Command", command])
            return "Okay, running it."
        except Exception as exc:  # noqa: BLE001
            return f"Couldn't run that: {exc}"

    # ---- power ---------------------------------------------------------------

    @staticmethod
    def power(command: str = "") -> str:
        command = (command or "").lower()
        if "lock" in command:
            subprocess.Popen(["rundll32.exe", "user32.dll,LockWorkStation"])
            return "Locking the screen."
        if "cancel" in command:
            subprocess.Popen(["shutdown", "/a"])
            return "Shutdown cancelled."
        if "restart" in command or "reboot" in command:
            subprocess.Popen(["shutdown", "/r", "/t", "15"])
            return "Restarting in 15 seconds. Say cancel shutdown to stop."
        if "sleep" in command:
            subprocess.Popen(
                ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"]
            )
            return "Going to sleep."
        if "shut" in command or "power off" in command or "turn off" in command:
            subprocess.Popen(["shutdown", "/s", "/t", "15"])
            return "Shutting down in 15 seconds. Say cancel shutdown to stop."
        return "I'm not sure which power action you meant."

    # ---- reminders -----------------------------------------------------------

    @staticmethod
    def reminder(text: str, seconds) -> str:
        try:
            seconds = max(1, int(seconds))
        except (TypeError, ValueError):
            return "I didn't catch when to remind you."

        def _fire():
            # Fresh TTS engine in this thread to avoid clashing with the main one.
            try:
                import pyttsx3

                engine = pyttsx3.init()
                engine.say(f"Reminder: {text}")
                engine.runAndWait()
            except Exception:  # noqa: BLE001
                print(f"\n⏰ REMINDER: {text}")

        threading.Timer(seconds, _fire).start()
        mins = round(seconds / 60, 1)
        when = f"{seconds} seconds" if seconds < 60 else f"{mins} minutes"
        return f"Okay, I'll remind you in {when}."
