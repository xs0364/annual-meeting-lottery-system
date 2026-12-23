@echo off
cd /d %~dp0
start "nianhui-api" cmd /k services\api\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir services\api --host 0.0.0.0 --port 18100
start "nianhui-screen" cmd /k npm --workspace @nianhui/screen run preview
start "nianhui-h5" cmd /k npm --workspace @nianhui/h5 run preview
echo.
echo  大屏   http://localhost:15173/
echo  总控台 http://localhost:15173/control
echo  手机   http://localhost:15174/?e=NH2027
