@echo off
rem Called by the root launchers (which use setlocal).
rem Prefer a regular Python, never a free-threaded build.
set "DAKM_PYTHON="
set "DAKM_CHECK=import sys, sysconfig; sys.exit(not (sys.version_info >= (3, 10) and sys.maxsize > 2**32 and not sysconfig.get_config_var('Py_GIL_DISABLED')))"

rem Prefer the default launcher interpreter if it is compatible.
py -c "%DAKM_CHECK%" >nul 2>&1
if not errorlevel 1 (
    set "DAKM_PYTHON=py"
    goto selected
)
rem An explicitly selected version omits the free-threaded t suffix.
for %%V in (3.14 3.13 3.12 3.11 3.10 3.15) do (
    py -V:%%V -c "%DAKM_CHECK%" >nul 2>&1
    if not errorlevel 1 (
        set "DAKM_PYTHON=py -V:%%V"
        goto selected
    )
)
rem Also support Python installations without the Windows py launcher.
python -c "%DAKM_CHECK%" >nul 2>&1
if not errorlevel 1 (
    set "DAKM_PYTHON=python"
    goto selected
)
set "DAKM_CHECK="
echo [ERROR] Regular 64-bit Python 3.10 or newer is required.
echo Free-threaded Python builds ^(such as 3.14t^) are not supported by these launchers.
echo Run py --list to see installed versions.
exit /b 1

:selected
set "DAKM_CHECK="
exit /b 0
