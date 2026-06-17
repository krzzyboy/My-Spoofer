@echo off
title Spoofer - Builder
color 0A

echo ============================================
echo        Spoofer - Auto Builder
echo ============================================
echo.

:: Check for admin
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo [!] Not running as Administrator. Relaunching with admin rights...
    powershell -Command "Start-Process '%~f0' -Verb RunAs"
    exit /b
)

echo [+] Running as Administrator - OK
echo.

:: Check if Python is installed
python --version >nul 2>&1
if %errorlevel% == 0 (
    echo [+] Python already installed - OK
    goto :install_deps
)

echo [!] Python not found. Downloading Python 3.12...
echo.

:: Download Python installer
curl -L "https://www.python.org/ftp/python/3.12.4/python-3.12.4-amd64.exe" -o "%TEMP%\python_installer.exe"

if not exist "%TEMP%\python_installer.exe" (
    echo [!] Failed to download Python. Check your internet connection.
    pause
    exit /b 1
)

echo [+] Installing Python with PATH support...
echo.

:: Install Python silently with all options
"%TEMP%\python_installer.exe" /quiet InstallAllUsers=1 PrependPath=1 Include_test=0 Include_launcher=1

:: Wait a moment for install to finish
timeout /t 5 /nobreak >nul

:: Refresh PATH in this session
call refreshenv >nul 2>&1

:: Try python again after install
python --version >nul 2>&1
if %errorlevel% neq 0 (
    :: Try with full path
    set "PYTHON_PATH=C:\Program Files\Python312\python.exe"
    if not exist "%PYTHON_PATH%" set "PYTHON_PATH=C:\Python312\python.exe"
) else (
    set "PYTHON_PATH=python"
)

echo [+] Python installed successfully.
echo.

:: Clean up installer
del "%TEMP%\python_installer.exe" >nul 2>&1

:install_deps
echo [+] Installing / upgrading pip...
python -m pip install --upgrade pip --quiet

echo [+] Installing PyInstaller...
python -m pip install pyinstaller --quiet

if %errorlevel% neq 0 (
    echo [!] Failed to install PyInstaller.
    pause
    exit /b 1
)

echo [+] PyInstaller ready.
echo.

:: Make sure Spoofer.py is in the same folder as this bat
if not exist "%~dp0Spoofer.py" (
    echo [!] Spoofer.py not found in the same folder as this build.bat
    echo     Make sure both files are in the same folder.
    pause
    exit /b 1
)

echo [+] Found Spoofer.py - OK
echo.
echo [+] Building exe... this may take a minute.
echo.

cd /d "%~dp0"
python -m PyInstaller --onefile --noconsole --name "Spoofer" Spoofer.py

if %errorlevel% neq 0 (
    echo.
    echo [!] Build failed. Check the output above for errors.
    pause
    exit /b 1
)

echo.
echo ============================================
echo  Build complete!
echo  Your exe is at: %~dp0dist\Spoofer.exe
echo ============================================
echo.

:: Clean up PyInstaller junk, keep only the exe
echo [+] Cleaning up build files...
rmdir /s /q "%~dp0build" >nul 2>&1
del "%~dp0Spoofer.spec" >nul 2>&1

echo [+] Done. Open the dist folder to find your exe.
echo.

:: Open the dist folder automatically
explorer "%~dp0dist"

pause
