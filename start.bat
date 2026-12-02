@echo off
setlocal
cd /d "%~dp0" || goto failed
call "%~dp0app\select-python.bat"
if errorlevel 1 goto failed
if "%~1"=="" goto gui

rem Arguments retain the former run.bat command-line interface.
%DAKM_PYTHON% -m app %*
exit /b %ERRORLEVEL%

:gui
echo Starting Digital Archive Knowledge Manager...
%DAKM_PYTHON% -c "import sys; print('Python:', sys.version.split()[0], sys.executable)"
if errorlevel 1 goto failed
%DAKM_PYTHON% -m app --debug gui
set "RESULT=%ERRORLEVEL%"
if "%RESULT%"=="0" exit /b 0
echo.
echo [ERROR] DAKM startup or execution failed. Exit code: %RESULT%
echo Review the messages above.
pause
exit /b %RESULT%

:failed
echo [ERROR] Could not start DAKM. Review the messages above.
pause
exit /b 1
