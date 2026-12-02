@echo off
setlocal
cd /d "%~dp0" || exit /b 1
call "%~dp0app\select-python.bat"
if errorlevel 1 goto failed
%DAKM_PYTHON% -c "import sys; print('Python:', sys.version.split()[0], sys.executable)"
if errorlevel 1 goto failed
%DAKM_PYTHON% -m unittest discover -s tests -v
set "RESULT=%ERRORLEVEL%"

echo.
echo Test exit code: %RESULT%
echo.
pause
exit /b %RESULT%

:failed
pause
exit /b 1
