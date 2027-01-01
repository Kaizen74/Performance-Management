@echo off
title SGAA
cd /d "%~dp0"
if exist "start.py" goto unzipped
echo Unzip the whole folder first, then open "Start SGAA" from inside it.
pause
exit /b 1

:unzipped
rem Use a suitable Python that is already here. The newest one may be too new.
set "PY="
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "PYTHON_MANAGER_CONFIRM=false"
call :try py -3.13
call :try py -3.14
call :try py -3.12
call :try py -3.11
call :try python
if defined PY goto start

rem Otherwise ask Python's own install manager for the right one.
where pymanager >nul 2>&1
if errorlevel 1 goto missing
echo Getting Python 3.13 for SGAA. This happens once.
pymanager install 3.13
call :try py -3.13
if defined PY goto start

:missing
echo SGAA needs Python, which is free.
echo.
echo 1. Open the Microsoft Store and install "Python Install Manager",
echo    or get it from https://www.python.org/downloads/
echo 2. Open "Start SGAA" again. It then fetches the right version by itself.
echo.
pause
exit /b 1

:start
%PY% start.py
if errorlevel 1 pause
exit /b

:try
if defined PY goto :eof
%* -c "import sys; sys.exit(not (3, 11) <= sys.version_info[:2] <= (3, 14))" >nul 2>&1
if not errorlevel 1 set "PY=%*"
goto :eof
