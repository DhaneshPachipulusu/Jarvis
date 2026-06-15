"""Resolves file locations for both development and a packaged (PyInstaller) exe.

- Bundled, read-only resources (config.json, the speech model) live next to the
  code in dev, and inside the PyInstaller bundle (_MEIPASS) when frozen.
- User data that must be writable (the API key) lives in %APPDATA%\\DhaneshAssistant,
  because an installed exe under Program Files cannot write to its own folder.
"""

import os
import sys

FROZEN = getattr(sys, "frozen", False)

if FROZEN:
    RESOURCE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    RESOURCE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resource(*rel: str) -> str:
    """Path to a bundled, read-only resource."""
    return os.path.join(RESOURCE_DIR, *rel)


def user_data_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "DhaneshAssistant")
    os.makedirs(path, exist_ok=True)
    return path


def user_env_path() -> str:
    return os.path.join(user_data_dir(), ".env")


def log_path() -> str:
    return os.path.join(user_data_dir(), "dhanesh.log")
