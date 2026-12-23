#ifdef TestBuild
[Registry]
Root: HKLM64; Subkey: "Software\{#AppName}"; Flags: dontcreatekey uninsdeletekey

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\{#AppName}"
#else
[Registry]
Root: HKLM64; Subkey: "Software\SoftTunes"; Flags: dontcreatekey uninsdeletekey
#endif

[Code]
// Copyright (C) 2026 Mr-Aurevo-X
// SPDX-License-Identifier: GPL-3.0-or-later
// SoftTunes-specific include for the shared app.iss.
// - WebView2 profile: %ProgramData%\Mr-Aurevo-X\SoftTunes\WebView2\<SID> (see PRIVACY.md), not removed here.
// - HKLM\Software\SoftTunes: key that signs the undo journal, removed on uninstall.
//   The "(Test)" variant has its own key and its own data folder: only those are removed with it.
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
