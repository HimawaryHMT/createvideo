@echo off
setlocal enabledelayedexpansion
title CreateVideo - Master Launcher (Chay cung luc 3 loai video)
cd /d "%~dp0"

echo =====================================================================
echo        CREATEVIDEO - MASTER LAUNCHER (CHAY CUNG LUC 3 VIDEO)
echo =====================================================================
echo.
echo  Dang kich hoat dong thoi ca 3 loai video tren 3 cua so rieng biet:
echo.
echo    [1/3] Video Tu vung giao tiep       ^> run_daily.bat
echo    [2/3] Video English Quiz (16-18s)   ^> run_quiz_daily.bat
echo    [3/3] Video Doan tu tieng Anh (5s)  ^> run_guess_daily.bat
echo.
echo =====================================================================

start "CreateVideo - [1/3] Tu Vung" cmd /c call "%~dp0run_daily.bat"
start "CreateVideo - [2/3] English Quiz" cmd /c call "%~dp0run_quiz_daily.bat"
start "CreateVideo - [3/3] Doan Tu 5s" cmd /c call "%~dp0run_guess_daily.bat"

echo.
echo [OK] Da kich hoat thanh cong ca 3 tien trinh render song song!
echo  - Ban co the theo doi tien do truc tiep tren 3 cua so vua mo.
echo  - Khi hoan thanh, tat ca video se nam trong thu muc: output\
echo =====================================================================
echo Cua so tong se tu dong dong sau 3 giay...
ping -n 4 127.0.0.1 >nul
exit 0
