@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul || goto nopython
echo 청년이지툰 화면을 엽니다. 끝내려면 이 창을 닫으세요.
start "" /b cmd /c "timeout /t 2 >nul & start http://127.0.0.1:8765"
if exist "youth_welfare_backend\.venv\Scripts\python.exe" (
  start "" /b /d "%~dp0youth_welfare_backend" "%~dp0youth_welfare_backend\.venv\Scripts\python.exe" -m uvicorn app.api:app --host 127.0.0.1 --port 8000 --log-level warning
  echo 백엔드: http://127.0.0.1:8000/docs  ^(이 창을 닫으면 함께 꺼집니다^)
)
python easytoon_app\web\server.py 8765
pause
exit /b

:nopython
echo Python이 없어 파일로 바로 엽니다.
start "" "easytoon_app\web\index.html"
pause
