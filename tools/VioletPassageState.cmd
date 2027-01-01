@echo off
rem Starts VioletPassageState.ps1 next to this file, for this one run without changing PowerShell's settings.
rem The window stays open afterwards, also if the script stops with an error, so you can read what it says.
powershell.exe -NoProfile -ExecutionPolicy Bypass -NoExit -File "%~dp0VioletPassageState.ps1"
