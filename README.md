# Dhanesh — Personal Voice Assistant

A Siri/Alexa-style assistant for Windows. Listens offline for a wake word, then
uses Google Gemini to understand free-form commands and act on them — opening and
closing apps, launching Chrome with a specific profile, web searches, and answering
questions out loud.

```
🎤 Mic → Vosk (offline STT) → wake word → command → Gemini (intent) → action → 🔊 reply
```

## One-time setup

1. **Create a virtual environment and install dependencies**
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. **Download the offline speech model** (~40 MB)
   ```powershell
   python setup_model.py
   ```

3. **Add your Gemini API key**
   - Copy `.env.example` to `.env`
   - Paste your key (get one at https://aistudio.google.com/apikey)
   ```
   GEMINI_API_KEY=AIza...your_key...
   ```
   *(Without a key it still runs, using a simpler offline command parser.)*

## Run

**As a tray app (recommended):**
```powershell
.venv\Scripts\python.exe src\tray_app.py
```
An icon appears near the clock with an on/off toggle. On first run it asks for your
Gemini key in a popup.

**As a console (for development / seeing logs):**
```powershell
.venv\Scripts\python.exe src\main.py
```

> To package this into a single `.exe` / installer to give to someone else, see
> **[DISTRIBUTE.md](DISTRIBUTE.md)** (run `.\build.ps1`).

Then say **"Mini"** (or "Computer"), wait for *"Hi Dhanesh, how can I help?"*, and give
a command:

- "open vs code"
- "open mongo"
- "open chrome with my dhanesh profile"
- "close chrome"
- "search for fastest car in the world"
- "what is the capital of France"

Say **"stop"** or press `Ctrl+C` to quit.

## Customizing

Everything lives in **`config.json`** — no code changes needed:

- `wake_words` — what wakes it up.
- `apps` — map a spoken name to an executable. Each entry has:
  - `path` — the exe path or command,
  - `process` — the process name used to **close** it,
  - `shell` — `true` for commands like `code`.
- `chrome_profiles` — map a spoken profile name (e.g. `"dhanesh"`) to a Chrome
  profile directory (`"Default"`, `"Profile 1"`, ...). To find yours, open
  `chrome://version` while logged into that profile and look at "Profile Path".
- `gemini_model` — which Gemini model to use.

## Start automatically when the laptop opens

Press `Win+R`, type `shell:startup`, and drop a shortcut to **run.bat** in that
folder. It will launch on every login.

## Project layout

| File | Role |
|------|------|
| `src/main.py` | Main loop: wake → listen → understand → act → speak |
| `src/listener.py` | Offline mic + Vosk speech-to-text + wake word |
| `src/brain.py` | Gemini intent parsing (with offline fallback) |
| `src/actions.py` | Opens/closes apps, web search |
| `src/speaker.py` | Offline text-to-speech |
| `config.json` | All your settings and app mappings |
| `setup_model.py` | Downloads the Vosk speech model |
