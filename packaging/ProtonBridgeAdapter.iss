#ifndef StageDir
#define StageDir ".."
#endif
#ifndef OutputDir
#define OutputDir "..\dist"
#endif
[Setup]
AppId={{3B1F9B04-580C-4C7F-B78B-E9C7F716405B}
AppName=Proton Bridge Adapter
AppVersion=0.1.0
AppVerName=Proton Bridge Adapter 0.1.0
AppPublisher=TinkerBlazed
AppPublisherURL=https://github.com/TinkerBlazed/proton-bridge-adapter
AppSupportURL=https://github.com/TinkerBlazed/proton-bridge-adapter/issues
AppUpdatesURL=https://github.com/TinkerBlazed/proton-bridge-adapter/releases
DefaultDirName={localappdata}\Programs\Proton Bridge Adapter
DefaultGroupName=Proton Bridge Adapter
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#OutputDir}
OutputBaseFilename=Proton-Bridge-Adapter-0.1.0-win-x64-setup
UninstallDisplayIcon={app}\proton-bridge-adapter.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ChangesEnvironment=yes
CloseApplications=no
RestartApplications=no
VersionInfoVersion=0.1.0
VersionInfoCompany=TinkerBlazed
VersionInfoDescription=Proton Bridge Adapter Windows installer
VersionInfoProductName=Proton Bridge Adapter
VersionInfoProductVersion=0.1.0
[Files]
Source: "{#StageDir}\proton-bridge-adapter.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\bridge.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\Setup-Bridge.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\SKILL.md"; DestDir: "{app}\optional-skill"; Flags: ignoreversion
[Icons]
Name: "{group}\Proton Bridge Adapter Guide"; Filename: "{app}\README.md"
[Code]
const
  PathKey = 'Environment';
  OwnerKey = 'Software\TinkerBlazed\ProtonBridgeAdapter';

function SameEntry(A, B: String): Boolean;
begin
  A := Trim(A);
  B := Trim(B);
  if (Length(A) >= 2) and (A[1] = '"') and (A[Length(A)] = '"') then
    A := Copy(A, 2, Length(A) - 2);
  Result := CompareText(RemoveBackslashUnlessRoot(A), RemoveBackslashUnlessRoot(B)) = 0;
end;

function ContainsEntry(Value, Entry: String): Boolean;
var I: Integer; Part: String;
begin
  Result := False;
  repeat
    I := Pos(';', Value);
    if I = 0 then Part := Value else Part := Copy(Value, 1, I - 1);
    if SameEntry(Part, Entry) then begin Result := True; Exit; end;
    if I = 0 then Exit;
    Delete(Value, 1, I);
  until False;
end;

procedure AddUserPath();
var Value, Entry, Managed: String;
begin
  Entry := ExpandConstant('{app}');
  if not RegQueryStringValue(HKCU, PathKey, 'Path', Value) then Value := '';
  if ContainsEntry(Value, Entry) then Exit;
  if RegQueryStringValue(HKCU, OwnerKey, 'ManagedPath', Managed) and
    (not SameEntry(Managed, Entry)) then
    RaiseException('Existing PATH ownership differs. Uninstall the old package before changing its folder.');
  if (Value <> '') and (Value[Length(Value)] <> ';') then Value := Value + ';';
  if not RegWriteExpandStringValue(HKCU, PathKey, 'Path', Value + Entry) then
    RaiseException('Could not register the adapter on the current user PATH.');
  if not RegWriteStringValue(HKCU, OwnerKey, 'ManagedPath', Entry) then
    RaiseException('Could not record ownership of the added PATH entry.');
end;

procedure RemoveUserPath();
var Value, Entry, Part, Output: String; I: Integer; Removed, FirstPart: Boolean;
begin
  if not RegQueryStringValue(HKCU, OwnerKey, 'ManagedPath', Entry) then Exit;
  if not SameEntry(Entry, ExpandConstant('{app}')) then Exit;
  if RegQueryStringValue(HKCU, PathKey, 'Path', Value) then begin
    Output := ''; Removed := False; FirstPart := True;
    repeat
      I := Pos(';', Value);
      if I = 0 then Part := Value else Part := Copy(Value, 1, I - 1);
      if (not Removed) and SameEntry(Part, Entry) then Removed := True
      else begin
        if not FirstPart then Output := Output + ';';
        Output := Output + Part; FirstPart := False;
      end;
      if I = 0 then Break;
      Delete(Value, 1, I);
    until False;
    if Removed then
      if not RegWriteExpandStringValue(HKCU, PathKey, 'Path', Output) then
        RaiseException('Could not remove the adapter PATH entry.');
  end;
  RegDeleteValue(HKCU, OwnerKey, 'ManagedPath');
  RegDeleteKeyIfEmpty(HKCU, OwnerKey);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then AddUserPath();
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then RemoveUserPath();
end;
