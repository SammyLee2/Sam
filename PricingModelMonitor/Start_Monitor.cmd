@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
"runtime\python\python.exe" -X utf8 "scripts\monthly_monitor.py" %*
set "RUN_RESULT=%ERRORLEVEL%"
popd
if not "%RUN_RESULT%"=="0" if /i not "%~1"=="--no-open" pause
exit /b %RUN_RESULT%
