@echo off
setlocal
cd /d "%~dp0" || exit /b 1
call "%~dp0app\select-python.bat"
if errorlevel 1 goto failed

if not exist requirements.txt goto missing_files
if not exist requirements-gui.txt goto missing_files

%DAKM_PYTHON% -c "import sys; print('Python:', sys.version.split()[0], sys.executable)"
if errorlevel 1 goto failed
echo Installing DAKM dependencies...
%DAKM_PYTHON% -m pip --version >nul 2>&1
if errorlevel 1 (
    %DAKM_PYTHON% -m ensurepip --upgrade
    if errorlevel 1 goto failed
)
%DAKM_PYTHON% -m pip install -r requirements.txt -r requirements-gui.txt
if errorlevel 1 goto failed
%DAKM_PYTHON% -c "import openpyxl, odf; from PySide6 import QtWidgets"
if errorlevel 1 goto failed

echo.
echo [OK] Installation completed.
echo Start DAKM with start.bat.
pause
exit /b 0

:missing_files
echo [ERROR] Place install.bat in the DAKM repository root with both requirements files.

:failed
echo [ERROR] Installation failed. Review the messages above.
pause
exit /b 1
