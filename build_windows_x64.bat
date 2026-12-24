@echo off
setlocal
cd /d "%~dp0"
set ROLLINGMILL_EXPECT_BITS=64
python -c "import struct,sys; print('Python bits:', struct.calcsize('P')*8); sys.exit(0 if struct.calcsize('P')*8==64 else 1)" || (echo Install 64-bit Python 3.12 and retry.& pause & exit /b 1)
python -m pip install -r requirements-build.txt || goto failed
python build_app.py || goto failed
echo Build complete: dist\RollingMillApp-windows-x64.exe
pause
exit /b 0
:failed
echo BUILD FAILED
pause
exit /b 1
