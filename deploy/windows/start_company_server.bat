@echo off
chcp 65001 >nul
title Al Akkad Accounting - Central Multi-Device Sync Server
echo ========================================================================
echo   شركة العقاد للإنتاج الإعلامي والفني - خادم المزامنة المركزي للأجهزة
echo   تصميم وتطوير: المهندس / حذيفة الحميري , +967776604099 , @h_iaa94
echo ========================================================================
echo.
cd /d "%~dp0..\..\backend"

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] تجهيز البيئة وتثبيت المتطلبات للمرة الأولى...
    python -m venv .venv
    .venv\Scripts\pip install -r requirements.txt
)

echo [2/3] تحديث قاعدة البيانات وتهيئة الحسابات الأساسية...
.venv\Scripts\alembic upgrade head
.venv\Scripts\python -m app.cli init-db

echo.
echo [3/3] تشغيل خادم المزامنة المركزي على جميع واجهات الشبكة (المنفذ 8000)...
echo ------------------------------------------------------------------------
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /i "IPv4"') do (
    for /f "tokens=1" %%b in ("%%a") do (
        echo   رابط الربط على شبكة المكتب Wi-Fi / LAN: http://%%b:8000/api/v1
    )
)
echo   انسخ هذا الرابط أو رمز الربط AKKAD-LINK من داخل التطبيق لربط جميع الهواتف والأجهزة!
echo ------------------------------------------------------------------------
echo.
.venv\Scripts\uvicorn app.main:app --host 0.0.0.0 --port 8000
pause
