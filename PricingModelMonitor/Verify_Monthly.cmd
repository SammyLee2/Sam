@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
set "R_HOME=%CD%\runtime\R"
set "PATH=%R_HOME%\bin\x64;%PATH%"
"runtime\python\python.exe" -X utf8 "acceptance\stl-monthly-r\verify_monthly.py" --rscript "%R_HOME%\bin\x64\Rscript.exe" --out "%CD%\state\monthly-reference"
if errorlevel 1 goto failed
"runtime\python\python.exe" -X utf8 "scripts\test_monthly.py"
if errorlevel 1 goto failed
echo PASS - independent monthly references and folder lifecycle.
popd
if /i not "%~1"=="--no-pause" pause
exit /b 0
:failed
popd
if /i not "%~1"=="--no-pause" pause
exit /b 1
