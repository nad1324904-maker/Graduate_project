@echo off
rem Bam dup file nay de chay tool thu PLC (plc_tool.py). Lan dau se tu cai thu vien (can Internet).
cd /d "%~dp0"
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY (where python >nul 2>nul && set PY=python)
if not defined PY (
  echo Chua cai Python. Tai Python 3.11 tai https://www.python.org/downloads/ , khi cai nho tick "Add python.exe to PATH".
  pause
  exit /b 1
)
%PY% -c "import customtkinter, serial" >nul 2>nul
if errorlevel 1 (
  echo Dang cai thu vien customtkinter + pyserial ...
  %PY% -m pip install customtkinter pyserial
  if errorlevel 1 (
    echo Cai thu vien that bai - kiem tra Internet roi chay lai.
    pause
    exit /b 1
  )
)
%PY% plc_tool.py
if errorlevel 1 pause
