"""Executes structured intents: open / close apps, web search, etc."""

import difflib
import glob
import os
import re
import subprocess
import urllib.parse
import webbrowser

import psutil

from system_actions import SystemControl

# Windows window-focusing (pywin32 ships as a dependency of pyttsx3).
try:
    import win32con
    import win32gui
    import win32process
    _HAS_WIN32 = True
except ImportError:  # pragma: no cover - non-Windows
    _HAS_WIN32 = False


class Actions:
    def __init__(self, config: dict):
        self._apps = config.get("apps", {})
        self._websites = config.get("websites", {})
        self._chrome_profiles = config.get("chrome_profiles", {})
        self._chrome_default = config.get("chrome_default_profile", "")
        self._search_engine = config.get(
            "default_search_engine", "https://www.google.com/search?q="
        )
        self._sys = SystemControl()
        self._start_index = None  # lazily-built map of Start-menu app shortcuts

    # ---- routing -------------------------------------------------------------

    def execute(self, intent: dict) -> str:
        action = (intent.get("action") or "").lower()
        direction = (intent.get("direction") or "").lower()
        level = intent.get("level")
        query = intent.get("query", "")

        if action == "open":
            return self.open_app(intent.get("target", ""), intent.get("profile", ""))
        if action == "close":
            return self.close_app(intent.get("target", ""))
        if action == "search":
            return self.web_search(query)
        if action == "browser_search":
            return self._sys.browser_search(query)
        if action == "volume":
            return self._sys.volume(direction, level)
        if action == "brightness":
            return self._sys.brightness(direction, level)
        if action == "type":
            return self._sys.type_text(query, bool(intent.get("submit")))
        if action == "hotkey":
            return self._sys.hotkey(intent.get("keys"))
        if action == "press":
            return self._sys.press(intent.get("key"), intent.get("count", 1))
        if action == "scroll":
            return self._sys.scroll(direction or "down", intent.get("amount", 600))
        if action == "media":
            return self._sys.media(direction or "play")
        if action == "mouse":
            return self._sys.mouse(intent.get("mouse_action", "click"), direction,
                                   intent.get("amount", 120))
        if action == "youtube":
            return self.play_youtube(query)
        if action == "time":
            return self._sys.now_time()
        if action == "date":
            return self._sys.today_date()
        if action == "weather":
            return self._sys.weather(query)
        if action == "news":
            webbrowser.open("https://news.google.com")
            return "Here are the latest headlines."
        if action == "run":
            return self._sys.run_command(intent.get("command", ""))
        if action == "system":
            return self._sys.power(query or direction)
        if action == "reminder":
            return self._sys.reminder(query, intent.get("seconds"))
        if action == "answer":
            # Gemini already wrote the spoken answer into "reply".
            return intent.get("reply", "")
        return intent.get("reply", "Sorry, I can't do that yet.")

    # ---- app matching --------------------------------------------------------

    def _match_app(self, name: str):
        """Find the closest configured app to the spoken name."""
        name = (name or "").strip().lower()
        if not name:
            return None, None
        if name in self._apps:
            return name, self._apps[name]
        # substring match (e.g. "code" -> "vs code")
        for key, cfg in self._apps.items():
            if key in name or name in key:
                return key, cfg
        # fuzzy fallback
        match = difflib.get_close_matches(name, list(self._apps.keys()), n=1, cutoff=0.6)
        if match:
            return match[0], self._apps[match[0]]
        return None, None

    # ---- running / focus helpers --------------------------------------------

    @staticmethod
    def _running_pids(proc_name: str):
        """PIDs of running processes matching this executable name."""
        if not proc_name:
            return []
        pids = []
        for proc in psutil.process_iter(["name", "pid"]):
            if proc.info["name"] and proc.info["name"].lower() == proc_name.lower():
                pids.append(proc.info["pid"])
        return pids

    @staticmethod
    def _focus_pids(pids) -> bool:
        """Bring the first visible top-level window owned by one of these PIDs to front."""
        if not _HAS_WIN32 or not pids:
            return False
        pid_set = set(pids)
        found = []

        def _enum(hwnd, _):
            if not win32gui.IsWindowVisible(hwnd) or not win32gui.GetWindowText(hwnd):
                return
            _, wpid = win32process.GetWindowThreadProcessId(hwnd)
            if wpid in pid_set:
                found.append(hwnd)

        win32gui.EnumWindows(_enum, None)
        for hwnd in found:
            try:
                if win32gui.IsIconic(hwnd):
                    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                win32gui.SetForegroundWindow(hwnd)
                return True
            except Exception:  # noqa: BLE001
                try:
                    win32gui.BringWindowToTop(hwnd)
                    return True
                except Exception:  # noqa: BLE001
                    continue
        return False

    # ---- installed-app discovery (Start menu) --------------------------------

    def _scan_start_menu(self) -> dict:
        roots = [
            os.path.join(os.environ.get("ProgramData", ""),
                         "Microsoft", "Windows", "Start Menu", "Programs"),
            os.path.join(os.environ.get("APPDATA", ""),
                         "Microsoft", "Windows", "Start Menu", "Programs"),
        ]
        index = {}
        for root in roots:
            if not root or not os.path.isdir(root):
                continue
            for path in glob.glob(os.path.join(root, "**", "*.lnk"), recursive=True):
                name = os.path.splitext(os.path.basename(path))[0].lower()
                index.setdefault(name, path)
        return index

    def _find_start_menu_app(self, name: str):
        if self._start_index is None:
            self._start_index = self._scan_start_menu()
        name = (name or "").strip().lower()
        if not name:
            return None
        if name in self._start_index:
            return self._start_index[name]
        for app, path in self._start_index.items():
            if name in app or app in name:
                return path
        match = difflib.get_close_matches(name, list(self._start_index), n=1, cutoff=0.7)
        return self._start_index[match[0]] if match else None

    # ---- youtube -------------------------------------------------------------

    def play_youtube(self, query: str) -> str:
        if not query:
            return "What would you like me to play?"
        search = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query)
        try:
            import requests

            r = requests.get(search, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
            ids = re.findall(r'"videoId":"([\w-]{11})"', r.text)
            if ids:
                webbrowser.open(f"https://www.youtube.com/watch?v={ids[0]}")
                return f"Playing {query} on YouTube."
        except Exception:  # noqa: BLE001
            pass
        webbrowser.open(search)
        return f"Searching YouTube for {query}."

    # ---- risk check for full-power command mode ------------------------------

    _RISKY = re.compile(
        r"\b(del|erase|rm|remove-item|rmdir|rd|format|diskpart|reg\s+delete|"
        r"shutdown|restart-computer|stop-computer|taskkill|net\s+user|"
        r"set-executionpolicy|new-item.*-force|cipher|bcdedit)\b",
        re.IGNORECASE,
    )

    def is_risky(self, command: str) -> bool:
        return bool(self._RISKY.search(command or ""))

    def _website_url(self, name: str):
        """Resolve a spoken name to a URL: known sites, or a bare domain like 'x.com'."""
        name = (name or "").strip().lower()
        if not name:
            return None
        if name in self._websites:
            return self._websites[name]
        # substring match, e.g. "open youtube please" -> youtube
        for site, url in self._websites.items():
            if site in name:
                return url
        if "." in name and " " not in name:  # sounds like a domain
            return "https://" + name
        return None

    # ---- open ----------------------------------------------------------------

    def open_app(self, name: str, profile: str = "") -> str:
        key, cfg = self._match_app(name)

        if cfg is None:
            # 1) Maybe it's a website.
            url = self._website_url(name)
            if url:
                webbrowser.open(url)
                return f"Opening {name}."
            # 2) Maybe it's an installed app found in the Start menu.
            shortcut = self._find_start_menu_app(name)
            if shortcut:
                os.startfile(shortcut)  # type: ignore[attr-defined]
                return f"Opening {name}."
            # 3) Last resort: let Windows try to resolve it by name.
            try:
                os.startfile(name)  # type: ignore[attr-defined]
                return f"Opening {name}."
            except Exception:  # noqa: BLE001
                return f"Sorry, I couldn't find {name} as an app or website."

        # If it's already running, focus it instead of launching a duplicate —
        # unless the app is flagged to allow multiple instances, or the user
        # asked for a specific Chrome profile (that opens a distinct window).
        wants_new_profile = key == "chrome" and bool(profile)
        if not cfg.get("allow_multiple") and not wants_new_profile:
            pids = self._running_pids(cfg.get("process", ""))
            if pids:
                if self._focus_pids(pids):
                    return f"{key} is already open. Bringing it to the front."
                return f"{key} is already running."

        args = [cfg["path"]]

        # Chrome: open the named profile, or fall back to the configured default.
        if key == "chrome":
            directory = self._chrome_profiles.get(profile.lower()) if profile else None
            directory = directory or self._chrome_default
            if directory:
                args.append(f"--profile-directory={directory}")

        try:
            subprocess.Popen(args, shell=cfg.get("shell", False))
            label = key + (f" with {profile} profile" if profile else "")
            return f"Opening {label}."
        except FileNotFoundError:
            return f"I know {key}, but its path in config.json looks wrong."
        except Exception as exc:  # noqa: BLE001
            return f"Couldn't open {key}: {exc}"

    # ---- close ---------------------------------------------------------------

    def close_app(self, name: str) -> str:
        key, cfg = self._match_app(name)
        proc_name = (cfg or {}).get("process")
        if not proc_name:
            return f"I'm not sure which process {name} is, so I won't close it."

        killed = 0
        for proc in psutil.process_iter(["name"]):
            if proc.info["name"] and proc.info["name"].lower() == proc_name.lower():
                try:
                    proc.terminate()
                    killed += 1
                except Exception:  # noqa: BLE001
                    pass
        if killed:
            return f"Closed {key}."
        return f"{key} doesn't seem to be running."

    # ---- search --------------------------------------------------------------

    def web_search(self, query: str) -> str:
        if not query:
            return "What would you like me to search for?"
        url = self._search_engine + urllib.parse.quote_plus(query)
        webbrowser.open(url)
        return f"Searching for {query}."
