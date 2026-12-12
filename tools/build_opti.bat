@echo off
REM Copyright (C) 2026 Mr-Aurevo-X
REM SPDX-License-Identifier: GPL-3.0-or-later
cd /d "%~dp0.."
set ROOT=%CD%
set DISTDIR=%ROOT%\dist\SoftTunes
set DISTEXE=%DISTDIR%\SoftTunes.exe

REM Dedicated build venv (.venv, gitignored): only the runtime requirements + PyInstaller,
REM so nothing from the global Python ends up in the exe.
set PY=%ROOT%\.venv\Scripts\python.exe
if not exist "%PY%" (
  python -m venv "%ROOT%\.venv"
  if errorlevel 1 exit /b 1
)
"%PY%" -m pip install --disable-pip-version-check -q -r "%ROOT%\requirements.txt" -r "%ROOT%\requirements-build.txt"
if errorlevel 1 exit /b 1

REM Repo-local PyInstaller cache (build\ is gitignored): parallel builds of other apps
REM cannot corrupt the shared %LOCALAPPDATA%\pyinstaller cache.
set PYINSTALLER_CONFIG_DIR=%ROOT%\build\pyinstaller-cache

REM Exe version resource (FileVersion / ProductVersion) from version.json (also syncs the UI version; must run before minify_js stages ui)
"%PY%" "%ROOT%\tools\gen_version_info.py"
if errorlevel 1 exit /b 1

"%PY%" "%ROOT%\tools\minify_js.py"

call "%ROOT%\tools\download_presentmon.bat"
if errorlevel 1 exit /b 1

call "%ROOT%\tools\download_lhm.bat"
if errorlevel 1 exit /b 1

"%PY%" -m PyInstaller --noconfirm --clean ^
  --distpath "%ROOT%\dist" ^
  --workpath "%ROOT%\host\build" ^
  "%ROOT%\host\Opti.spec"

if not exist "%DISTEXE%" (
  echo Build failed - expected %DISTEXE%
  exit /b 1
)
copy /Y "%ROOT%\host\SoftTunes.exe.config" "%DISTDIR%\SoftTunes.exe.config" >nul

echo.
echo OK: %DISTDIR%

REM Optional: "tools\build_opti.bat setup" also builds dist\SoftTunes-Setup-<version>.exe (Inno Setup 6)
REM and dist\SoftTunes.zip (one SoftTunes folder: the program, _internal, README.txt and the license files).
if /i "%~1"=="setup" (
  "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%ROOT%\installer\Build-Installer.ps1"
  if errorlevel 1 exit /b 1
  if exist "%ROOT%\build\zip" rmdir /s /q "%ROOT%\build\zip"
  mkdir "%ROOT%\build\zip\SoftTunes"
  xcopy /e /i /q /y "%DISTDIR%" "%ROOT%\build\zip\SoftTunes" >nul
  copy /Y "%ROOT%\LICENSE" "%ROOT%\build\zip\SoftTunes\LICENSE" >nul
  copy /Y "%ROOT%\NOTICE" "%ROOT%\build\zip\SoftTunes\NOTICE" >nul
  copy /Y "%ROOT%\THIRD_PARTY_NOTICES.md" "%ROOT%\build\zip\SoftTunes\THIRD_PARTY_NOTICES.md" >nul
  copy /Y "%ROOT%\packaging\README.txt" "%ROOT%\build\zip\SoftTunes\README.txt" >nul
  if exist "%ROOT%\dist\SoftTunes.zip" del /q "%ROOT%\dist\SoftTunes.zip"
  REM ZipFile with forward slashes, not Compress-Archive (Windows PowerShell 5.1 writes backslashes).
  "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -Command "[AppContext]::SetSwitch('Switch.System.IO.Compression.ZipFile.UseBackslash', $false); Add-Type -AssemblyName System.IO.Compression.FileSystem; [IO.Compression.ZipFile]::CreateFromDirectory('%ROOT%\build\zip\SoftTunes', '%ROOT%\dist\SoftTunes.zip', 'Optimal', $true)"
  if errorlevel 1 exit /b 1
)
exit /b 0
