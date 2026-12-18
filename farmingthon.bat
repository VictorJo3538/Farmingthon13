@echo off
setlocal
cd /d "%~dp0"
echo 청년이지툰 화면을 엽니다. 끝내려면 이 창을 닫으세요.
echo.

set "PY="
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY goto havepy
where python >nul 2>nul
if not errorlevel 1 set "PY=python"
if not defined PY goto nopython
:havepy

if not exist "%~dp0easytoon_app\web\server.py" goto noserver

rem --- (선택) 백엔드: Farmingthon13-main\backend\.venv 와 Farmingthon13-main\.env 가 있을 때만 자동 실행 ---
if exist "%~dp0Farmingthon13-main\backend\.venv\Scripts\python.exe" if exist "%~dp0Farmingthon13-main\.env" (
  start "" /b /d "%~dp0Farmingthon13-main\backend" "%~dp0Farmingthon13-main\backend\.venv\Scripts\python.exe" -m uvicorn main:app --host 127.0.0.1 --port 8000 --log-level warning
  echo 백엔드: http://127.0.0.1:8000/docs
)

start "" /min powershell -NoProfile -Command "Start-Sleep -Seconds 2; Start-Process 'http://127.0.0.1:8765'"
%PY% "%~dp0easytoon_app\web\server.py" 8765
goto end

:nopython
echo 파이썬을 찾지 못했습니다. https://www.python.org 에서 설치한 뒤 다시 실행하세요.
goto end

:noserver
echo 이 파일과 같은 폴더에 easytoon_app\web\server.py 가 없습니다.
echo 현재 위치: %~dp0

:end
echo.
pause
