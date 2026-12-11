[Run]
Filename: "{app}\{#ExeName}"; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,{#StringChange(AppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent shellexec

[Code]
// Copyright (c) 2026 Mr-Aurevo-X. All rights reserved.
// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// SoftTunes-specific include for the shared app.iss (DevTreeTemplates/installer).
// - [Run] above replaces the kit's launch entry (runAfterInstall=false in installer.json):
//   SoftTunes.exe has a requireAdministrator manifest, so it must be started with
//   ShellExecute (shellexec) to get the UAC prompt from a per-user (non-elevated) setup.
// - .NET Framework 4.7.2+ check: pythonnet (netfx runtime) loads LibreHardwareMonitorLib
//   for CPU/GPU sensors. Windows 10 1803+ and Windows 11 ship it. Missing = warning only:
//   the app still runs, sensors fall back to the non-.NET path.
#define CustomPrepare

const
  SoftTunesNetFxMinRelease = 461808;

function SoftTunes_NetFxOk(): Boolean;
var
  Release: Cardinal;
begin
  Result := RegQueryDWordValue(HKLM64, 'SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full', 'Release', Release)
            and (Release >= SoftTunesNetFxMinRelease);
end;

function Custom_Prepare(): String;
var
  Msg: String;
begin
  Result := '';
  if SoftTunes_NetFxOk() then
  begin
    Log('SoftTunes: .NET Framework 4.7.2+ detected.');
    exit;
  end;
  Log('SoftTunes: .NET Framework 4.7.2+ NOT detected (hardware sensors will use the fallback).');
  if ActiveLanguage = 'fr' then
    Msg := '.NET Framework 4.7.2 ou plus récent est introuvable.' + #13#10 +
           'SoftTunes fonctionnera, mais les capteurs CPU/GPU (LibreHardwareMonitor) seront limités.' + #13#10#13#10 +
           'Installez .NET Framework 4.8 depuis https://dotnet.microsoft.com/download/dotnet-framework/net48'
  else
    Msg := '.NET Framework 4.7.2 or later was not found.' + #13#10 +
           'SoftTunes will run, but CPU/GPU sensors (LibreHardwareMonitor) will be limited.' + #13#10#13#10 +
           'Install .NET Framework 4.8 from https://dotnet.microsoft.com/download/dotnet-framework/net48';
  SuppressibleMsgBox(Msg, mbInformation, MB_OK, IDOK);
end;
