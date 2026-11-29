@echo off
rem Gateway demo launcher (delegates to unified start_all.bat with live bts.aero + OpenSky enabled).
cd /d "%~dp0"
set GATEWAY_BTS_BOARD=1
if "%GATEWAY_AIRPORT%"=="" set GATEWAY_AIRPORT=LZIB
call "%~dp0start_all.bat" %*
