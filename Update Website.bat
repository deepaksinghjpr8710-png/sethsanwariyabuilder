@echo off
rem Double-click: updates the website once from the Excel file.
title Update Website
chcp 65001 >nul
cd /d "%~dp0"
set "GITBASH=%ProgramFiles%\Git\bin\bash.exe"
if not exist "%GITBASH%" set "GITBASH=%LocalAppData%\Programs\Git\bin\bash.exe"
if not exist "%GITBASH%" (
  echo Git for Windows is not installed. Get it from https://git-scm.com
  pause
  exit /b 1
)
set FROM_BAT=1
"%GITBASH%" "./update-site.sh" %*
set RESULT=%ERRORLEVEL%
echo.
pause
exit /b %RESULT%
