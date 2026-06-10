@echo off
title Nails Keta - serveri lokal (mbylleni kete dritare per ta ndalur)
cd /d "%~dp0backend"

echo ============================================================
echo   NAILS KETA - po niset serveri lokal
echo ============================================================
echo.

REM instalo varesite vetem nese mungojne
python -c "import fastapi, uvicorn" 1>nul 2>nul
if errorlevel 1 (
    echo Po instalohen varesite Python ^(vetem here e pare^)...
    python -m pip install -r requirements.txt
    echo.
)

echo Faqja do te hapet ne shfletues pas pak sekondash:
echo    Faqja publike : http://localhost:8000
echo    Paneli admin  : http://localhost:8000/admin   ^(admin / changeme^)
echo.
echo Per ta NDALUR serverin, thjesht mbylleni kete dritare.
echo.

REM hap shfletuesin pasi serveri te jete gati (ne nje proces te vecante)
start "" cmd /c "timeout /t 4 >nul & start http://localhost:8000/ & start http://localhost:8000/admin"

python -m uvicorn main:app --host 127.0.0.1 --port 8000
