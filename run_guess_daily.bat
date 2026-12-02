@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "PY="

:: 1. Kiem tra python tren PATH
where python >nul 2>&1
if %ERRORLEVEL% equ 0 (
    set "PY=python"
    goto :check_packages
)

:: 2. Kiem tra duong dan Python codex-runtime
if exist "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" (
    set "PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
    goto :check_packages
)

:: 3. Kiem tra py launcher
where py >nul 2>&1
if %ERRORLEVEL% equ 0 (
    set "PY=py -3"
    goto :check_packages
)

:check_packages
if not defined PY (
    echo [ERROR] KHONG TIM THAY PYTHON TREN MAY!
    echo Vui long cai dat Python 3.10 tro len tai: https://www.python.org/
    pause
    exit /b 1
)

!PY! -c "import PIL, edge_tts" >nul 2>&1
if !ERRORLEVEL! neq 0 (
    echo [THONG BAO] Phat hien thieu thu vien can thiet: pillow hoac edge-tts.
    echo Dang tu dong cai dat tu requirements.txt...
    !PY! -m pip install -r "%~dp0requirements.txt"
    !PY! -c "import PIL, edge_tts" >nul 2>&1
    if !ERRORLEVEL! neq 0 (
        echo [ERROR] Cai dat that bai. Vui long mo Terminal va chay thu cong: pip install -r requirements.txt
        pause
        exit /b 1
    )
    echo [OK] Da cai dat xong cac thu vien can thiet!
)

:found

echo [CreateVideo-Guess] Dang su dung Python: !PY!
!PY! run_guess_daily.py

if !ERRORLEVEL! neq 0 (
    echo [ERROR] Co loi xay ra khi tao video Doan Tu - Ma loi: !ERRORLEVEL!
    pause
    exit /b !ERRORLEVEL!
)

echo.
echo [OK] Hoan tat tao video Doan Tu thanh cong! Cua so se tu dong tat sau 2 giay...
ping -n 3 127.0.0.1 >nul
exit 0
