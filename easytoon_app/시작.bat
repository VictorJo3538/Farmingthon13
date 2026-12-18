@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not defined PORT set "PORT=8765"
where python >nul 2>nul || goto nopython
netstat -ano | findstr /r /c:"127\.0\.0\.1:%PORT% .*LISTENING" >nul && goto busy

python -c "import openai,pydantic,httpx" >nul 2>nul && goto ready
echo 필요한 패키지를 설치합니다.
python -m pip install --disable-pip-version-check -q openai "pydantic>=2" httpx || goto fail

:ready
set "BACK=%~dp0..\youth_welfare_backend"
if not exist "%BACK%\.venv\Scripts\python.exe" goto web
netstat -ano | findstr /r /c:"127\.0\.0\.1:8000 .*LISTENING" >nul && goto web
start "" /b /d "%BACK%" "%BACK%\.venv\Scripts\python.exe" -m uvicorn app.api:app --host 127.0.0.1 --port 8000 --log-level warning

:web
if not defined NOBROWSER start "" /b cmd /c "timeout /t 2 >nul & start http://127.0.0.1:%PORT%"
echo 화면: http://127.0.0.1:%PORT%   (끝내려면 이 창을 닫으세요)
python web\server.py %PORT%
pause
exit /b

:busy
echo %PORT% 포트에 이미 서버가 켜져 있습니다. 먼저 끈 뒤 다시 실행해 주세요.
pause
exit /b

:nopython
echo Python이 없습니다. https://www.python.org 에서 설치해 주세요.
pause
exit /b

:fail
echo 패키지 설치에 실패했습니다. 인터넷 연결을 확인해 주세요.
pause
