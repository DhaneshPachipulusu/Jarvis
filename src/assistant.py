"""The assistant engine: runs the listen->understand->act loop on a background
thread that the tray icon can enable, pause, or stop."""

import threading
import time

import paths
import settings
from actions import Actions
from brain import Brain
from listener import Listener
from speaker import Speaker


class Assistant:
    def __init__(self, on_status=None):
        self.on_status = on_status or (lambda s: None)
        self.config = settings.load_config()
        self._enabled = True
        self._quit = False
        self._thread = None
        self._error = None
        self.speaker = self.brain = self.actions = self.listener = None

    # ---- lifecycle -----------------------------------------------------------

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._quit = True

    def is_alive(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    # ---- toggle --------------------------------------------------------------

    @property
    def enabled(self) -> bool:
        return self._enabled

    def set_enabled(self, value: bool):
        self._enabled = bool(value)
        self._emit_status()

    def toggle(self):
        self.set_enabled(not self._enabled)

    def reload_key(self):
        """Re-create the brain after the user updates their API key."""
        self.brain = Brain(api_key=settings.load_api_key(), model=self.config["gemini_model"])
        self._emit_status()

    # ---- status --------------------------------------------------------------

    def _emit_status(self):
        if self._error:
            self.on_status(self._error)
        elif self._quit:
            self.on_status("Stopped")
        elif not self._enabled:
            self.on_status("Paused")
        else:
            self.on_status("Listening")

    # ---- main loop -----------------------------------------------------------

    def _run(self):
        try:
            self.speaker = Speaker()
            self.brain = Brain(api_key=settings.load_api_key(),
                               model=self.config["gemini_model"])
            self.actions = Actions(self.config)
            self.listener = Listener(
                model_path=paths.resource(*self.config["vosk_model_path"].split("/")),
                wake_words=self.config["wake_words"],
            )
        except SystemExit as exc:
            self._error = f"Error: {exc}"
            self._emit_status()
            return
        except Exception as exc:  # noqa: BLE001
            self._error = f"Error: {exc}"
            self._emit_status()
            return

        self._emit_status()
        timeout = self.config.get("command_timeout_seconds", 6)

        while not self._quit:
            if not self._enabled:
                time.sleep(0.2)
                continue
            heard = self.listener.wait_for_wake_word(
                is_active=lambda: self._enabled and not self._quit
            )
            if heard is None:
                continue
            try:
                self._handle_command(timeout)
            except Exception as exc:  # noqa: BLE001
                print(f"⚠️  Error handling command: {exc}")
        self._emit_status()

    def _handle_command(self, timeout):
        sp, br, ac, ls = self.speaker, self.brain, self.actions, self.listener
        sp.say(self.config["greeting"])

        intent = None
        if br.has_ai():
            intent = br.understand_audio(ls.record_command_wav(max_seconds=timeout))
        if intent is None:
            command = ls.listen_command(timeout)
            if not command:
                sp.say("I didn't hear anything.")
                return
            print(f"📝 Heard: {command}")
            intent = br.understand(command)

        print(f"🧠 Intent: {intent}")
        action = (intent.get("action") or "").lower()

        if action == "quit":
            sp.say("Okay, going to sleep. Tap the tray icon to wake me.")
            self.set_enabled(False)
            return

        if action == "run":
            if not self.config.get("allow_full_power", True):
                sp.say("Full power mode is turned off.")
                return
            command = intent.get("command", "")
            if not command:
                sp.say("I didn't get a command to run.")
                return
            if intent.get("confirm") or ac.is_risky(command):
                sp.say(f"This will run: {command}. Say yes to confirm.")
                if not br.is_affirmative(ls.record_command_wav(max_seconds=4)):
                    sp.say("Cancelled.")
                    return

        reply = ac.execute(intent)
        sp.say(reply or intent.get("reply", "Done."))
