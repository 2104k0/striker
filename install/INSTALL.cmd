@echo off
setlocal
where node >nul 2>nul || (echo Node.js is required. Install Node.js 18 or newer. & exit /b 1)
node "%~dp0striker-install.mjs" %*
exit /b %errorlevel%
