; Resolvent installer script for Inno Setup 6.
; Build: iscc installer\resolvent.iss   (after PyInstaller has produced dist\Resolvent)
; The AppId and the taskbar ID below must never change between versions.

#define AppName "Resolvent"
#define AppVersion "2.0.0"
#define AppPublisher "Vince Retutal"
#define AppExeName "Resolvent.exe"
#define AppId "{{a6ce12dd-0642-445b-adda-65ae1f1db031}"
#define AppUserModelID "VinceRetutal.Resolvent"
#ifndef SourceDir
  #define SourceDir "..\dist\Resolvent"
#endif

[Setup]
AppId={#AppId}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL=https://github.com/kapoyhimousername/resolvent-win
AppSupportURL=https://github.com/kapoyhimousername/resolvent-win
AppCopyright=© 2026 Vince Retutal
VersionInfoVersion=2.0.0.0
VersionInfoCompany={#AppPublisher}
VersionInfoDescription=Resolvent Setup
VersionInfoProductName={#AppName}
VersionInfoProductVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
; "Only for me" is the default. The dialog lets the user choose all users instead.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
UsedUserAreasWarning=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Windows 11 or later
MinVersion=10.0.22000
OutputDir=output
OutputBaseFilename=Resolvent-{#AppVersion}-win-x64-setup
SetupIconFile=..\assets\icons\Resolvent.ico
UninstallDisplayIcon={app}\{#AppExeName}
UninstallDisplayName={#AppName}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
; Tells Explorer to refresh icons after installing, so no Explorer restart is needed.
ChangesAssociations=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExeName}"; AppUserModelID: "{#AppUserModelID}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; AppUserModelID: "{#AppUserModelID}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Start Resolvent"; Flags: nowait postinstall skipifsilent
