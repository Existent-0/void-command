; Inno Setup script for the Void Command installer.
; Build (after tools/release.py stage):
;   iscc /DAppVersion=0.10.0 packaging\installer.iss
; Installs per user into %LOCALAPPDATA%\Programs\VoidCommand, so updates can replace files
; without an administrator prompt. Commands and settings live elsewhere
; (Documents\Void Command and %APPDATA%\VoidCommand) and are never touched.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "Void Command"
#define AppExe "VoidCommand.exe"

[Setup]
AppId={{9BDE8A4A-24B9-4567-863D-9044E42D030E}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Existent_0
AppPublisherURL=https://github.com/Existent-0/void-command
DefaultDirName={localappdata}\Programs\VoidCommand
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\out\release
OutputBaseFilename=VoidCommand-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
LicenseFile=..\LICENSE
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\out\stage\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "Existent0.VoidCommand"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "Existent0.VoidCommand"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Start {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Files added later by updates aren't in the installer's list; remove the whole folder.
Type: filesandordirs; Name: "{app}"
; Downloaded updates and backups (commands and settings are kept).
Type: filesandordirs; Name: "{localappdata}\VoidCommand\updates"

[Registry]
; "Start with Windows" (set in Settings) is removed on uninstall.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "VoidCommand"; Flags: uninsdeletevalue dontcreatekey
