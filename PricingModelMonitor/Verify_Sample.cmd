@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
set "SUITE=acceptance\scl-golden-2027q1-r1"
"runtime\python\python.exe" -X utf8 "%SUITE%\verify.py" "dist\data"
if errorlevel 1 goto failed
"runtime\node\node.exe" "%SUITE%\check_ui.mjs" "dist" "dist\data"
if errorlevel 1 goto failed
echo PASS - STL sample matches the independent reference.
popd
if /i not "%~1"=="--no-pause" pause
exit /b 0
:failed
echo FAIL - Check the snapshot ID and restore the supplied golden inputs before retrying.
popd
if /i not "%~1"=="--no-pause" pause
exit /b 1
