@echo off
rem ============================================================
rem  DocKit one-click rebuild: clean -> pack -> engine selftest
rem  Usage:
rem    tools\rebuild.bat                (default python)
rem    tools\rebuild.bat D:\other\python.exe
rem ============================================================
setlocal
set "PY=D:\webtools\python\python.exe"
if not "%~1"=="" set "PY=%~1"
set "ROOT=%~dp0.."

echo [1/4] Using python: %PY%
"%PY%" --version || (echo ERROR: python not found & exit /b 1)

echo [2/4] Cleaning old cache and dist ...
rd /s /q "%ROOT%\build\app"  2>nul
rd /s /q "%ROOT%\dist\DocKit" 2>nul

echo [3/4] Building exe (takes 1-2 min) ...
pushd "%ROOT%"
"%PY%" -m PyInstaller build\app.spec --noconfirm
if errorlevel 1 (echo ERROR: build failed & popd & exit /b 1)
popd

echo [4/4] Engine self-test on the packaged exe ...
"%ROOT%\dist\DocKit\DocKit.exe" --engine-test --test-out "%TEMP%\dockit_selftest"
if errorlevel 1 (echo ERROR: self-test failed & exit /b 1)

echo.
echo ===== DONE: dist\DocKit\DocKit.exe is up to date =====
endlocal
