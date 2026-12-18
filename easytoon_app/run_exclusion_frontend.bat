@echo off
rem Existing ExclusionGraphPage test launcher: mock backend (8000) + Vite frontend (5173)
rem Close both console windows to stop.
cd /d "%~dp0.."
start "mock-backend" cmd /k "set PYTHONIOENCODING=utf-8&& python -m easytoon_app.mock_backend"
cd /d "%~dp0frontend"
if not exist node_modules call npm install --no-audit --no-fund
start "" "http://127.0.0.1:5173/"
call npm run dev
