; Inno Setup script. build.py runs it and passes AppVersion, AppFiles and Output.

#ifndef AppVersion
  #error Run build.py instead of compiling this file directly.
#endif

[Setup]
; Never change AppId: it is how Windows recognises a new version as an upgrade.
AppId={{7C0B6D0E-4B0D-4C0E-9B57-2F5E7A1D3C86}
AppName=Open Gallery
AppVersion={#AppVersion}
AppVerName=Open Gallery {#AppVersion}
AppPublisher=Open Gallery
VersionInfoVersion={#AppVersion}
; Installs for the current user, so no administrator password is needed.
PrivilegesRequired=lowest
DefaultDirName={autopf}\Open Gallery
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#Output}
OutputBaseFilename=OpenGallery-Setup-{#AppVersion}
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\OpenGallery.exe
UninstallDisplayName=Open Gallery
WizardStyle=modern
Compression=lzma2
SolidCompression=yes

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked

[InstallDelete]
; Clear out the previous version's files, some of which the new one may not have.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\licenses"

[Files]
Source: "{#AppFiles}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Open Gallery"; Filename: "{app}\OpenGallery.exe"
Name: "{autoprograms}\Open Gallery Manual"; Filename: "{app}\Open Gallery Manual.pdf"
Name: "{autodesktop}\Open Gallery"; Filename: "{app}\OpenGallery.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\OpenGallery.exe"; Description: "Open the gallery now"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; The user's copy of the collection, their settings and any images they kept.
Type: filesandordirs; Name: "{localappdata}\Open Gallery"

[Code]
const
  WebView2 = 'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';

function HasWebView2: Boolean;
var
  Version: String;
begin
  Result :=
    (RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\' + WebView2, 'pv', Version) or
     RegQueryStringValue(HKCU, 'Software\' + WebView2, 'pv', Version)) and
    (Version <> '') and (Version <> '0.0.0.0');
end;

function InitializeSetup: Boolean;
begin
  Result := True;
  if not HasWebView2 then
    Result := SuppressibleMsgBox(
      'Open Gallery needs Microsoft Edge WebView2, which was not found on this computer.' + #13#10 + #13#10 +
      'You can get it free from developer.microsoft.com/microsoft-edge/webview2.' + #13#10 + #13#10 +
      'Install Open Gallery anyway?', mbConfirmation, MB_YESNO, IDYES) = IDYES;
end;
