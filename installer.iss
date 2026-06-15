; Inno Setup script for the Dhanesh Assistant installer.
; Build the exe first (pyinstaller Dhanesh.spec --noconfirm), then compile this
; with Inno Setup (ISCC installer.iss). Output: installer\DhaneshAssistant-Setup.exe
;
; Get Inno Setup (free): https://jrsoftware.org/isdl.php

#define AppName "Dhanesh Assistant"
#define AppVersion "1.0"
#define AppExe "DhaneshAssistant.exe"

[Setup]
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Dhanesh
DefaultDirName={localappdata}\Programs\DhaneshAssistant
DefaultGroupName=Dhanesh Assistant
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=installer
OutputBaseFilename=DhaneshAssistant-Setup
SetupIconFile=assets\icon.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startupicon"; Description: "Start automatically when I sign in"; GroupDescription: "Startup:"

[Files]
Source: "dist\DhaneshAssistant\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Dhanesh Assistant"; Filename: "{app}\{#AppExe}"
Name: "{userdesktop}\Dhanesh Assistant"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon
Name: "{userstartup}\Dhanesh Assistant"; Filename: "{app}\{#AppExe}"; Tasks: startupicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Launch Dhanesh Assistant now"; Flags: nowait postinstall skipifsilent
