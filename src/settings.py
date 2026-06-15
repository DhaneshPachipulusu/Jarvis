"""Loads config and the user's Gemini API key, and saves the key."""

import json
import os
import shutil

from dotenv import load_dotenv

import paths


def load_config() -> dict:
    """In dev, read the project config directly. In the packaged app, use the user's
    editable copy in %APPDATA%, seeding it from the bundled default on first run."""
    if not paths.FROZEN:
        return _load(paths.resource("config.json"))
    user_cfg = os.path.join(paths.user_data_dir(), "config.json")
    if not os.path.exists(user_cfg):
        try:
            shutil.copyfile(paths.resource("config.json"), user_cfg)
        except Exception:  # noqa: BLE001
            return _load(paths.resource("config.json"))
    return _load(user_cfg)


def _load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_api_key() -> str:
    """Find the key: user data file first, then dev .env files, then the environment."""
    load_dotenv(paths.user_env_path(), override=True)
    if not paths.FROZEN:
        load_dotenv(paths.resource(".env"))
        load_dotenv(paths.resource("src", ".env"))
    key = os.getenv("GEMINI_API_KEY", "").strip()
    return "" if key == "your_api_key_here" else key


def save_api_key(key: str) -> None:
    key = (key or "").strip()
    with open(paths.user_env_path(), "w", encoding="utf-8") as f:
        f.write(f"GEMINI_API_KEY={key}\n")
    os.environ["GEMINI_API_KEY"] = key
