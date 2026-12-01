@echo off
cd /d "%~dp0"
py -m app %*
exit /b %errorlevel%
