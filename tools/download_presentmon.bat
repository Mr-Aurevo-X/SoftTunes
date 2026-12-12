@echo off
REM Copyright (C) 2026 Mr-Aurevo-X
REM SPDX-License-Identifier: GPL-3.0-or-later
setlocal
cd /d "%~dp0.."
set OUT=%CD%\tools\bin\PresentMon-x64.exe
if exist "%OUT%" (
  echo PresentMon already present: %OUT%
  exit /b 0
)
echo Downloading PresentMon 2.3.1...
REM SHA-256 of the official v2.3.1 release asset: a different file is deleted.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ErrorActionPreference='Stop';" ^
  "$u='https://github.com/GameTechDev/PresentMon/releases/download/v2.3.1/PresentMon-2.3.1-x64.exe';" ^
  "New-Item -ItemType Directory -Force -Path '%CD%\tools\bin' | Out-Null;" ^
  "Invoke-WebRequest -Uri $u -OutFile '%OUT%' -UseBasicParsing;" ^
  "if ((Get-FileHash -Algorithm SHA256 '%OUT%').Hash -ne '364E5D98D4D134BD54DD25C22ED2CA2F4883F8BC3ED6502BEE0C151E3436D30C') { Remove-Item -Force '%OUT%'; throw 'PresentMon: unexpected SHA-256' }"
if not exist "%OUT%" (
  echo Download failed.
  exit /b 1
)
echo OK %OUT%
exit /b 0
