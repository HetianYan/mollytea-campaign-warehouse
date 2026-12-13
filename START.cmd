@echo off
cd /d "%~dp0"
:menu
echo 1 Generate sample exports
echo 2 Load and validate
echo 3 Reproduce the wrong join
echo 4 Publish correct daily report
echo 5 Process late refund and replay
echo 6 Practice SQL
echo 7 Run independent tests
echo 8 Exit
choice /c 12345678
set step=%errorlevel%
if "%step%"=="8" exit /b
call run.cmd %step%
pause
goto menu
