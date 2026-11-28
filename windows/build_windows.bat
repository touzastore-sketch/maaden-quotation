@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0\.."
echo ============================================================
echo   Maaden Steel Works W.L.L. - Windows .exe Builder
echo ============================================================
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 3.10+ was not found in PATH.
    echo Please install Python from https://www.python.org/downloads/
    echo and make sure "Add Python to PATH" is checked.
    pause
    exit /b 1
)

if not exist ".venv" (
    echo [1/5] Creating virtual environment...
    python -m venv .venv
)

call .venv\Scripts\activate.bat

echo [2/5] Installing Windows desktop packaging dependencies...
python -m pip install --upgrade pip >nul
pip install pywebview pyinstaller reportlab pillow
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies. Check internet connection.
    pause
    exit /b 1
)

echo [3/5] Generating application icon and running automated tests...
python windows\make_icon.py
python -m unittest discover -s tests -v
if errorlevel 1 (
    echo [ERROR] Automated tests failed. Aborting build.
    pause
    exit /b 1
)

echo [4/5] Building standalone Windows executable (MaadenQuotation.exe)...
pyinstaller --clean --noconfirm windows\MaadenQuotation.spec
if errorlevel 1 (
    echo [ERROR] PyInstaller build failed.
    pause
    exit /b 1
)

echo.
echo [SUCCESS] Built: %CD%\dist\MaadenQuotation.exe

set "ISCC_EXE="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%ProgramFiles%\Inno Setup 6\ISCC.exe"

if defined ISCC_EXE (
    echo [5/5] Inno Setup detected! Building Windows Setup Installer...
    "%ISCC_EXE%" windows\installer.iss
    echo [SUCCESS] Installer built inside windows\output\MaadenQuotation-Setup.exe
) else (
    echo [5/5] Note: Inno Setup 6 not installed, skipped Setup installer.
    echo You can run dist\MaadenQuotation.exe directly on any Windows 10/11 PC!
)

echo.
echo Done!
pause
