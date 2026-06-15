# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the Dhanesh voice assistant (windowed tray app).

Build:  pyinstaller Dhanesh.spec --noconfirm
Output: dist/DhaneshAssistant/DhaneshAssistant.exe  (a folder you can zip or
        feed to the Inno Setup installer script).
"""

from PyInstaller.utils.hooks import collect_all

datas = [("config.json", "."), ("models", "models")]
binaries = []
hiddenimports = [
    "pyttsx3.drivers", "pyttsx3.drivers.sapi5",
    "win32com", "win32com.client", "comtypes.client",
    "pythoncom", "pywintypes",
]

# Pull in everything these packages need (native DLLs, data files, submodules).
for pkg in ("vosk", "sounddevice", "comtypes", "pycaw",
            "screen_brightness_control", "google.genai", "pystray", "PIL"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    ["src/tray_app.py"],
    pathex=["src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="DhaneshAssistant",
    debug=False,
    strip=False,
    upx=False,
    console=False,                 # windowed: no console pops up
    icon="assets/icon.ico",
)
coll = COLLECT(
    exe, a.binaries, a.datas,
    strip=False, upx=False,
    name="DhaneshAssistant",
)
