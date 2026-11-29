@echo off
setlocal
rem ============================================================================
rem GatewayHub Unified Launcher (Backend Server + AI/LLM + PC Web + Android)
rem   start_all.bat                  -> Start AI + Server + PC Web + ADB sync
rem   start_all.bat --build-android  -> Also build & install Android APK if ready
rem ============================================================================
cd /d "%~dp0"

if "%GATEWAY_AIRPORT%"=="" set GATEWAY_AIRPORT=LZIB
if "%GATEWAY_BTS_BOARD%"=="" set GATEWAY_BTS_BOARD=1
if "%OLLAMA_MODEL%"=="" set OLLAMA_MODEL=llama3.2

echo ================================================================
echo   GatewayHub Unified Launcher - Server + AI + PC Web + Android
echo   Default Airport: %GATEWAY_AIRPORT% - Live bts.aero + OpenSky
echo ================================================================

rem 1. Python .venv setup
if exist ".venv\Scripts\python.exe" goto :venv_ready
echo [1/5] Creating Python .venv and installing requirements...
python -m venv .venv
if errorlevel 1 goto :fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :fail
goto :ai_setup

:venv_ready
echo [1/5] Python .venv ready.

:ai_setup
rem 2. AI / LLM setup (.env API or local Ollama)
set USE_API=0
if not exist ".env" goto :check_ollama
findstr /r /i /c:"^LLM_PROVIDER=openai" /c:"^OPENAI_API_KEY=" /c:"^LLM_API_KEY=" /c:"^PERUN_API_KEY=" ".env" >nul
if not errorlevel 1 set USE_API=1
if "%USE_API%"=="1" goto :use_api

:check_ollama
set "OLLAMA_EXE="
where ollama >nul 2>nul
if not errorlevel 1 set "OLLAMA_EXE=ollama"
if "%OLLAMA_EXE%"=="" if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" set "OLLAMA_EXE=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
if "%OLLAMA_EXE%"=="" goto :no_ollama

echo [2/5] Checking local Ollama service for model %OLLAMA_MODEL%...
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing 'http://127.0.0.1:11434/api/tags' -TimeoutSec 1; exit 0 } catch { exit 1 }"
if errorlevel 1 (
    echo [2/5] Starting Ollama server in background...
    start "" /b "%OLLAMA_EXE%" serve >nul 2>nul
    timeout /t 2 /nobreak >nul
)
"%OLLAMA_EXE%" list | findstr /b /i "%OLLAMA_MODEL%" >nul
if errorlevel 1 (
    echo [2/5] Pulling Ollama model %OLLAMA_MODEL%...
    "%OLLAMA_EXE%" pull %OLLAMA_MODEL%
)
echo [2/5] Local Ollama ready with %OLLAMA_MODEL%.
goto :android_setup

:use_api
echo [2/5] Using external LLM API from .env - checking connection...
".venv\Scripts\python.exe" -m gateway.api.llm_health
goto :android_setup

:no_ollama
echo [2/5] Ollama not installed and no API key in .env - AI chat will be offline.
echo       Install https://ollama.com or set LLM_API_KEY in .env to enable Ask AI.

:android_setup
rem 3. Optional Android build & ADB reverse bridge (with full fallbacks)
set "ADB_EXE="
if exist "%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe" set "ADB_EXE=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"
if "%ADB_EXE%"=="" (
    where adb >nul 2>nul && set "ADB_EXE=adb"
)

if "%ADB_EXE%"=="" goto :no_adb
"%ADB_EXE%" get-state >nul 2>nul
if errorlevel 1 goto :no_device

if /i not "%~1"=="--build-android" goto :launch_android
if not exist "android\gradlew.bat" goto :no_gradle
if "%JAVA_HOME%"=="" (
    where java >nul 2>nul
    if errorlevel 1 goto :no_java
)
if not exist "android\local.properties" if "%ANDROID_HOME%"=="" if "%ANDROID_SDK_ROOT%"=="" if not exist "%LOCALAPPDATA%\Android\Sdk" goto :no_sdk

echo [3/5] Building and installing Android app...
pushd android
call gradlew.bat installDebug
set "GRADLE_ERR=%ERRORLEVEL%"
popd
if not "%GRADLE_ERR%"=="0" echo [3/5] Android build failed - continuing in PC Web mode.

:launch_android
echo [3/5] Android device/emulator detected: setting adb reverse tcp:8000 tcp:8000...
"%ADB_EXE%" reverse tcp:8000 tcp:8000 >nul 2>nul
"%ADB_EXE%" shell pm list packages com.example.myflight | findstr "com.example.myflight" >nul 2>nul
if not errorlevel 1 (
    echo [3/5] Launching MyFlight Android app...
    "%ADB_EXE%" shell am start -n com.example.myflight/.MainActivity >nul 2>nul
)
goto :open_browser

:no_adb
echo [3/5] ADB not found - skipping Android build and bridge, running PC Web mode.
goto :open_browser

:no_device
echo [3/5] No active Android emulator or device attached - skipping Android build/launch, running PC Web mode.
goto :open_browser

:no_gradle
echo [3/5] android\gradlew.bat not found - skipping Android build.
goto :launch_android

:no_java
echo [3/5] Java JDK not found - skipping Android build.
goto :launch_android

:no_sdk
echo [3/5] Android SDK not found - skipping Android build.
goto :launch_android

:open_browser
rem 4. Auto-open PC Web App in default browser once http://localhost:8000/api/health is ready
echo [4/5] Scheduling PC Web App launch at http://localhost:8000 ...
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "for ($i=0; $i -lt 30; $i++) { try { $r = Invoke-WebRequest -UseBasicParsing 'http://127.0.0.1:8000/api/health' -TimeoutSec 1; if ($r.StatusCode -eq 200) { Start-Process 'http://localhost:8000'; break } } catch {}; Start-Sleep -Milliseconds 700 }"

rem 5. Start unified FastAPI server
echo [5/5] Starting GatewayHub Server on http://localhost:8000 ...
echo       - PC Web App:   http://localhost:8000
echo       - Swagger Docs: http://localhost:8000/docs
echo       - Health Check: http://localhost:8000/api/health
echo.
".venv\Scripts\python.exe" run.py
goto :eof

:fail
echo [!] Setup failed. Check Python installation and network connection.
pause
