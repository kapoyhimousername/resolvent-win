; Resolvent installer script for Inno Setup 6.
; Build: iscc installer\resolvent.iss   (after PyInstaller has produced dist\Resolvent)
#if Ver < EncodeVer(6,5,0)
  #error Resolvent's installer needs Inno Setup 6.5 or later (for PNG wizard images).
#endif
; The AppId and the taskbar ID below must never change between versions.

#define AppName "Resolvent"
#define AppVersion "3.0.0"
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
VersionInfoVersion=3.0.0.0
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
; Brand images (R28). Inno Setup picks the size that fits the display scaling. PNG needs Inno Setup 6.5 or later.
WizardImageFile=..\assets\installer\wizard-202x386.png,..\assets\installer\wizard-269x515.png,..\assets\installer\wizard-336x643.png,..\assets\installer\wizard-403x772.png,..\assets\installer\wizard-430x824.png,..\assets\installer\wizard-498x953.png,..\assets\installer\wizard-534x1022.png
WizardSmallImageFile=..\assets\installer\wizard-small-58.png,..\assets\installer\wizard-small-77.png,..\assets\installer\wizard-small-97.png,..\assets\installer\wizard-small-116.png,..\assets\installer\wizard-small-124.png,..\assets\installer\wizard-small-143.png,..\assets\installer\wizard-small-159.png
Compression=lzma2/max
SolidCompression=yes
; Tells Explorer to refresh icons after installing, so no Explorer restart is needed.
ChangesAssociations=yes
CloseApplications=yes
RestartApplications=no
#ifdef Signed
; Sign-Release.ps1 passes the "resolventsign" command, which signs the installer and its uninstaller.
SignTool=resolventsign
SignedUninstaller=yes
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
#ifdef PublisherCert
Name: "trustcert"; Description: "Trust the publisher certificate on this PC (recommended). Windows then knows Resolvent comes from Vince Retutal and has not been changed. For an install only for you, Windows asks you to confirm."
#endif

; Libraries of an older version would stay beside the new ones. Settings and tests lie elsewhere.
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
#ifdef PublisherCert
Source: "{#PublisherCert}"; DestDir: "{app}"; DestName: "Resolvent-publisher.cer"; Flags: ignoreversion
#endif

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExeName}"; AppUserModelID: "{#AppUserModelID}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; AppUserModelID: "{#AppUserModelID}"; Tasks: desktopicon

[Run]
#ifdef PublisherCert
; Trusted Publishers: Windows accepts code signed by this certificate. Root: Windows trusts the certificate
; itself (it signs itself). For "Only for me" these go to your own stores, and Windows asks you to confirm the
; Root step. For all users they go to the machine stores, which the installer may change as an administrator.
Filename: "{sys}\certutil.exe"; Parameters: "{code:StoreScope} -f -addstore TrustedPublisher ""{app}\Resolvent-publisher.cer"""; StatusMsg: "Trusting the publisher certificate..."; Flags: runhidden waituntilterminated; Tasks: trustcert
Filename: "{sys}\certutil.exe"; Parameters: "{code:StoreScope} -f -addstore Root ""{app}\Resolvent-publisher.cer"""; StatusMsg: "Trusting the publisher certificate..."; Flags: runhidden waituntilterminated; Tasks: trustcert
#endif
Filename: "{app}\{#AppExeName}"; Description: "Start Resolvent"; Flags: nowait postinstall skipifsilent

#ifdef PublisherCert
[Code]
function StoreScope(Param: String): String;
begin
  if IsAdminInstallMode then
    Result := ''
  else
    Result := '-user';
end;
#endif
