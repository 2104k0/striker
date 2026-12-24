@echo off
setlocal
call "%~dp0install\INSTALL.cmd" %*
set "result=%errorlevel%"
if "%~1"=="" pause
exit /b %result%
