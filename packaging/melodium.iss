; iscc /DVersion=0.2.0 packaging\melodium.iss   (after PyInstaller)
#ifndef Version
  #define Version "0.2.0"
#endif

[Setup]
AppId={{24546311-448E-4D0E-ACB1-5D74F47911C3}
AppName=Melodium
AppVersion={#Version}
AppPublisher=Murat Emre Biçici
DefaultDirName={autopf}\Melodium
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=Melodium-{#Version}-setup
SetupIconFile=melodium.ico
UninstallDisplayIcon={app}\Melodium.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Melodium\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Melodium"; Filename: "{app}\Melodium.exe"

[Run]
; Known to the other ium programs from now on, also when it is never started on its own (Corium runs it inside itself)
Filename: "{app}\Melodium.exe"; Parameters: "--register"; Flags: runhidden waituntilterminated
Filename: "{app}\Melodium.exe"; Description: "{cm:LaunchProgram,Melodium}"; Flags: nowait postinstall skipifsilent
; A silent update: what was running runs again
Filename: "{app}\Melodium.exe"; Parameters: "--wait"; Flags: nowait; Check: WasRunning

[UninstallRun]
Filename: "{app}\Melodium.exe"; Parameters: "--quit"; RunOnceId: "Quit"; Flags: skipifdoesntexist

[UninstallDelete]
; The settings stay, the copies of the program icons go
Type: filesandordirs; Name: "{localappdata}\ium\melodium\icons"
Type: files; Name: "{localappdata}\ium\modules\melodium.json"
Type: filesandordirs; Name: "{localappdata}\ium\packs\melodium"
Type: filesandordirs; Name: "{app}\_internal"

[Code]
var
  Running: Boolean;

function WasRunning(): Boolean;
begin
  if Running then
  begin
    Sleep(2000);  // Corium, if it ran the module, takes it back when it is registered; then no copy of its own is started
    if FileExists(ExpandConstant('{localappdata}\ium\melodium\running.lock')) then
      Running := False;
  end;
  Result := Running;
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if Step = usPostUninstall then
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Melodium');
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  if FileExists(ExpandConstant('{app}\Melodium.exe')) then
  begin
    Running := WizardSilent and FileExists(ExpandConstant('{localappdata}\ium\melodium\running.lock'));
    Exec(ExpandConstant('{app}\Melodium.exe'), '--quit', '', SW_HIDE, ewWaitUntilTerminated, Code);
    Sleep(1500);
  end;
  Result := '';
end;
