#define AppName "Intentra"
#ifndef BuildAppVersion
  #define BuildAppVersion "1.0.0"
#endif
#define AppExeName "IntentraLauncher.exe"

#ifndef DistRoot
  #define DistRoot "..\dist"
#endif

#ifndef OutputDir
  #define OutputDir "..\dist\installer"
#endif

[Setup]
AppId={{27B6E3F7-42E8-4BE3-8E2E-2637A8F0C491}
AppName={#AppName}
AppVersion={#BuildAppVersion}
AppPublisher=Intentra
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir={#OutputDir}
OutputBaseFilename=Intentra-Setup
UninstallDisplayIcon={app}\{#AppExeName}
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.10240
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional icons:"

[Files]
Source: "{#DistRoot}\Intentra\*"; DestDir: "{app}\versions\{#BuildAppVersion}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#DistRoot}\IntentraLauncher.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent runasoriginaluser

[Code]
function GetFileAttributes(lpFileName: String): LongWord;
  external 'GetFileAttributesW@kernel32.dll stdcall';

function IsSafeManagedDirectory(const Directory: String; const AllowMissing: Boolean): Boolean;
var
  Attributes: LongWord;
begin
  Attributes := GetFileAttributes(Directory);
  if Attributes = $FFFFFFFF then
    Result := AllowMissing and not FileExists(Directory) and not DirExists(Directory)
  else
    Result := ((Attributes and $10) <> 0) and ((Attributes and $400) = 0);
end;

function IsVersionName(const Value: String): Boolean;
var
  I: Integer;
  Part: String;
  SeparatorCount: Integer;
begin
  Result := False;
  SeparatorCount := 0;
  Part := '';
  if Value = '' then
    Exit;
  for I := 1 to Length(Value) do
  begin
    if Value[I] = '.' then
    begin
      if (Part = '') or ((Length(Part) > 1) and (Part[1] = '0')) then
        Exit;
      SeparatorCount := SeparatorCount + 1;
      Part := '';
    end
    else if (Value[I] >= '0') and (Value[I] <= '9') then
      Part := Part + Value[I]
    else
      Exit;
  end;
  Result := (SeparatorCount = 2) and (Part <> '') and
    ((Part = '0') or (Part[1] <> '0'));
end;

function GetCustomParameter(const Name: String): String;
var
  I: Integer;
  Argument: String;
  Prefix: String;
begin
  Result := '';
  Prefix := '/' + Name + '=';
  for I := 1 to ParamCount do
  begin
    Argument := ParamStr(I);
    if CompareText(Copy(Argument, 1, Length(Prefix)), Prefix) = 0 then
    begin
      Result := Copy(Argument, Length(Prefix) + 1, Length(Argument));
      Exit;
    end;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  VersionsDirectory: String;
  TargetDirectory: String;
begin
  Result := '';
  VersionsDirectory := ExpandConstant('{app}\versions');
  TargetDirectory := VersionsDirectory + '\{#BuildAppVersion}';
  if not IsSafeManagedDirectory(ExpandConstant('{app}'), True) then
  begin
    Result := 'The Intentra installation directory is not a safe managed directory.';
    Exit;
  end;
  if not IsSafeManagedDirectory(VersionsDirectory, True) then
  begin
    Result := 'The Intentra versions path is unsafe or is a reparse point.';
    Exit;
  end;
  if not IsSafeManagedDirectory(TargetDirectory, True) then
  begin
    Result := 'The target Intentra version path is unsafe or is a reparse point.';
    Exit;
  end;
  if DirExists(TargetDirectory) then
    Result := 'The target Intentra version directory already exists; refusing to overwrite it.';
end;

function IsVersionDirectory(const Name: String): Boolean;
begin
  Result := IsVersionName(Name) and
    DirExists(ExpandConstant('{app}\versions\' + Name));
end;

function CompareVersionNames(const Left, Right: String): Integer;
var
  LeftPart: String;
  RightPart: String;
  LeftNumber: Int64;
  RightNumber: Int64;
  Index: Integer;
  LeftSeparator: Integer;
  RightSeparator: Integer;
begin
  Result := 0;
  LeftPart := Left;
  RightPart := Right;
  for Index := 1 to 3 do
  begin
    LeftSeparator := Pos('.', LeftPart);
    RightSeparator := Pos('.', RightPart);
    if LeftSeparator > 0 then
    begin
      LeftNumber := StrToInt64Def(Copy(LeftPart, 1, LeftSeparator - 1), -1);
      Delete(LeftPart, 1, LeftSeparator);
    end
    else
    begin
      LeftNumber := StrToInt64Def(LeftPart, -1);
      LeftPart := '';
    end;
    if RightSeparator > 0 then
    begin
      RightNumber := StrToInt64Def(Copy(RightPart, 1, RightSeparator - 1), -1);
      Delete(RightPart, 1, RightSeparator);
    end
    else
    begin
      RightNumber := StrToInt64Def(RightPart, -1);
      RightPart := '';
    end;
    if (LeftNumber < 0) or (RightNumber < 0) then
    begin
      Result := 0;
      Exit;
    end;
    if LeftNumber > RightNumber then
    begin
      Result := 1;
      Exit;
    end;
    if LeftNumber < RightNumber then
    begin
      Result := -1;
      Exit;
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  VersionsDirectory: String;
  FindRec: TFindRec;
  CurrentName: String;
  PreviousVersion: String;
  PreviousLocation: String;
  KeepPrevious: String;
  KeepPreviousValue: Boolean;
begin
  if CurStep <> ssPostInstall then
    Exit;

  VersionsDirectory := ExpandConstant('{app}\versions');
  CurrentName := '{#BuildAppVersion}';
  if not IsSafeManagedDirectory(VersionsDirectory, False) or
    not IsVersionDirectory(CurrentName) then
    Exit;
  PreviousVersion := GetCustomParameter('PREVIOUSVERSION');
  PreviousLocation := GetCustomParameter('PREVIOUSLOCATION');
  KeepPrevious := '';
  KeepPreviousValue := False;

  if PreviousVersion <> '' then
  begin
    if not IsVersionName(PreviousVersion) or
      (CompareText(PreviousVersion, CurrentName) = 0) or
      ((PreviousLocation <> 'versions') and (PreviousLocation <> 'legacy')) then
      Exit;
    if PreviousLocation = 'versions' then
    begin
      if not IsVersionDirectory(PreviousVersion) then
        Exit;
      KeepPreviousValue := True;
    end;
  end;

  if KeepPreviousValue then
    KeepPrevious := PreviousVersion
  else if PreviousVersion = '' then
  begin
    if FindFirst(VersionsDirectory + '\*', FindRec) then
    begin
      try
        repeat
          if ((FindRec.Attributes and $10) <> 0) and
            ((FindRec.Attributes and $400) = 0) then
            if IsVersionDirectory(FindRec.Name) and
              (CompareText(FindRec.Name, CurrentName) <> 0) and
              ((KeepPrevious = '') or
                (CompareVersionNames(FindRec.Name, KeepPrevious) > 0)) then
              KeepPrevious := FindRec.Name;
        until not FindNext(FindRec);
      finally
        FindClose(FindRec);
      end;
    end;
  end;

  if FindFirst(VersionsDirectory + '\*', FindRec) then
  begin
    try
      repeat
        if ((FindRec.Attributes and $10) <> 0) and
          ((FindRec.Attributes and $400) = 0) then
          if IsVersionDirectory(FindRec.Name) and
            (CompareText(FindRec.Name, CurrentName) <> 0) and
            (CompareText(FindRec.Name, KeepPrevious) <> 0) then
            if not DelTree(VersionsDirectory, FindRec.Name, True, True) then
              RaiseException('Could not safely remove an obsolete Intentra version directory.');
      until not FindNext(FindRec);
    finally
      FindClose(FindRec);
    end;
  end;
end;
