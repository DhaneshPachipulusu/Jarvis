"""Downloads and unpacks the small offline Vosk English model (~40 MB)."""

import os
import urllib.request
import zipfile

URL = "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"
ROOT = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(ROOT, "models")
ZIP_PATH = os.path.join(MODELS_DIR, "vosk-model.zip")
TARGET = os.path.join(MODELS_DIR, "vosk-model-small-en-us-0.15")


_last_pct = -1


def _progress(block_num, block_size, total_size):
    global _last_pct
    done = block_num * block_size
    pct = min(100, done * 100 // total_size) if total_size > 0 else 0
    if pct != _last_pct and pct % 10 == 0:
        _last_pct = pct
        print(f"  Downloading... {pct}%", flush=True)


def main() -> None:
    os.makedirs(MODELS_DIR, exist_ok=True)
    if os.path.isdir(TARGET):
        print(f"✅ Model already present at {TARGET}")
        return

    print(f"Fetching Vosk model from {URL}")
    urllib.request.urlretrieve(URL, ZIP_PATH, _progress)
    print("\n  Unzipping...")
    with zipfile.ZipFile(ZIP_PATH) as z:
        z.extractall(MODELS_DIR)
    os.remove(ZIP_PATH)
    print(f"✅ Done. Model ready at {TARGET}")


if __name__ == "__main__":
    main()
