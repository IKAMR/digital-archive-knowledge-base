@echo off
cd /d "%~dp0"

py -m unittest discover -s tests -v

set "RESULT=%ERRORLEVEL%"

echo.
echo Test exit code: %RESULT%
echo.
pause

exit /b %RESULT%