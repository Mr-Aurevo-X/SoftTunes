@echo off
REM Copyright (c) 2026 Mr-Aurevo-X. All rights reserved.
REM SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
cd /d "%~dp0.."
set ROOT=%CD%
set DISTEXE=%ROOT%\dist\SoftTunes.exe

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
  echo Build failed — expected onefile %DISTEXE%
  exit /b 1
)

if exist "%ROOT%\SoftTunes-dist" rmdir /S /Q "%ROOT%\SoftTunes-dist"
mkdir "%ROOT%\SoftTunes-dist"
copy /Y "%DISTEXE%" "%ROOT%\SoftTunes-dist\SoftTunes.exe" >nul
copy /Y "%ROOT%\host\SoftTunes.exe.config" "%ROOT%\SoftTunes-dist\SoftTunes.exe.config" >nul
copy /Y "%ROOT%\version.json" "%ROOT%\SoftTunes-dist\version.json" >nul
copy /Y "%DISTEXE%" "%ROOT%\SoftTunes.exe" >nul

echo.
echo OK onefile: %DISTEXE%
echo OK SoftTunes-dist: %ROOT%\SoftTunes-dist\SoftTunes.exe

REM Optional: "tools\build_opti.bat setup" also builds dist\SoftTunes-Setup-<version>.exe (Inno Setup 6, DevTreeTemplates/installer)
if /i "%~1"=="setup" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT%\installer\Build-Installer.ps1"
  if errorlevel 1 exit /b 1
)
exit /b 0
