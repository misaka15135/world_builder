@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, pydantic, webview, PIL, wb.app" >nul 2>&1
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m ensurepip >nul 2>&1
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto failed
)
if not exist "node_modules\.bin\esbuild.cmd" (
    call npm.cmd ci --no-fund --no-audit
    if errorlevel 1 goto failed
)
call npm.cmd run build
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -X utf8 -m wb %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo Check Python 3.13, WebView2 and Node.js, see README.md
pause
exit /b 1
