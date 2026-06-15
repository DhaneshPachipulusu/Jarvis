# Sharing Dhanesh Assistant with someone else

The app is a standalone Windows program — the other person does **not** need Python,
pip, or any setup. They just need their own free Gemini API key.

## What you build

Run this once (from the project root):

```powershell
.\build.ps1
```

It produces:
- **`dist\DhaneshAssistant\`** — the app folder (exe + everything bundled, incl. the
  offline speech model). ~180 MB.
- **`installer\DhaneshAssistant-Setup.exe`** — a one-click installer (only if Inno
  Setup is installed; otherwise this step is skipped).

## Two ways to give it to someone

### Option A — Zip (simplest, no extra tools)
Already created: **`DhaneshAssistant-Windows.zip`** (~81 MB).
1. Send them the zip.
2. They extract it anywhere (e.g. their Desktop).
3. They double-click **`DhaneshAssistant.exe`**.

### Option B — Real installer (most polished)
1. Install Inno Setup (free): https://jrsoftware.org/isdl.php
2. Run `.\build.ps1` again — it now produces `installer\DhaneshAssistant-Setup.exe`.
3. Send that single file. They run it; it installs, adds a Start-menu/desktop
   shortcut, and can auto-start at login (a checkbox during install).

## What the other person does (first run)

1. Launch the app. A small dialog pops up: **"Paste your Google Gemini API key."**
   - They get a free key at https://aistudio.google.com/apikey
   - Paste it, click OK. (Stored privately in `%APPDATA%\DhaneshAssistant\.env`.)
2. A **tray icon** appears near the clock. That's it — it's listening.
3. Say **"Mini"** (or "Computer") → it greets them → they speak a command.

## The tray icon (the "standard app" toggle)

Right-click (or left-click) the tray icon for the menu:
- **Status:** Listening / Paused
- **☑ Listening** — the on/off toggle. Uncheck to pause the mic; check to resume.
- **Set API key…** — change the key anytime.
- **Quit** — fully exit.

Saying *"go to sleep"* / *"stop listening"* also just **pauses** (un-checks Listening);
the app stays in the tray so they can re-enable it.

## Customizing per person

Each user gets their own editable copy of the settings at:

```
%APPDATA%\DhaneshAssistant\config.json
```

They can change wake words, add apps/websites, and set their own Chrome profiles
there — no rebuild needed. (The defaults are seeded from your build on first run,
so update `config.json` before building if you want different defaults.)

## Notes
- Logs (for troubleshooting) are written to `%APPDATA%\DhaneshAssistant\dhanesh.log`.
- Antivirus / SmartScreen may warn on first run because the exe is unsigned. They can
  click "More info → Run anyway". Code-signing removes this but needs a paid certificate.
