@echo off
rem VDiskTool - one-time QEMU setup for Windows.
rem Downloads the pinned qemu-img.exe and the DLLs it needs, then stages them
rem in vendor\qemu\win-x64\bin so VDiskTool finds them. Needs internet once.
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_qemu_win.ps1"
if errorlevel 1 (
    echo.
    echo Setup failed. Check the messages above, then run setup.bat again.
    exit /b 1
)
echo.
echo Done. You can now run VDiskTool.exe
pause
