; iscc /DVersion=0.2.1 packaging\melodium.iss   (after PyInstaller)
#ifndef Version
  #define Version "0.2.1"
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

[UninstallDelete]
; The settings stay, the copies of the program icons go
Type: filesandordirs; Name: "{localappdata}\ium\melodium\icons"
Type: filesandordirs; Name: "{app}\_internal"

[Code]
var
  Running: Boolean;

procedure Quit();  // and wait until Windows lets the program's file go: what still runs cannot be replaced or deleted
var
  Code, Tries: Integer;
  Taken: TFileStream;
begin
  if not FileExists(ExpandConstant('{app}\Melodium.exe')) then
    Exit;
  Exec(ExpandConstant('{app}\Melodium.exe'), '--quit', '', SW_HIDE, ewWaitUntilTerminated, Code);
  for Tries := 1 to 80 do
  begin
    Sleep(250);
    try
      Taken := TFileStream.Create(ExpandConstant('{app}\Melodium.exe'), fmOpenReadWrite);
      Taken.Free;
      Exit;
    except
    end;
  end;
end;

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
var
  Packs: String;
begin
  if Step = usUninstall then
    Quit();
  if Step = usPostUninstall then
  begin
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Melodium');
    Packs := ExpandConstant('{localappdata}\ium\packs\melodium');
    if not FileExists(Packs + '\host.txt') then  // with it the module belongs to Corium, which goes on running it
    begin
      DelTree(Packs, True, True, True);
      DeleteFile(ExpandConstant('{localappdata}\ium\modules\melodium.json'));
    end;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Running := WizardSilent and FileExists(ExpandConstant('{app}\Melodium.exe')) and FileExists(ExpandConstant('{localappdata}\ium\melodium\running.lock'));
  Quit();
  Result := '';
end;
