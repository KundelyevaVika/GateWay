@echo off
rem Gateway demo launcher for Windows.
rem   start_demo.bat        - flights from OpenSky / recorded sample
rem   start_demo.bat live   - Bratislava only: official bts.aero departures board (real gates and statuses)
cd /d "%~dp0"

if "%OLLAMA_MODEL%"=="" set OLLAMA_MODEL=llama3.2
if /i "%~1"=="live" set GATEWAY_BTS_BOARD=1

if not exist ".venv\Scripts\activate.bat" (
    echo [setup] Creating .venv and installing packages, this takes a minute...
    python -m venv .venv || goto :fail
    call ".venv\Scripts\activate.bat"
    pip install -r requirements.txt || goto :fail
) else (
    call ".venv\Scripts\activate.bat"
)

set USE_API=0
if exist ".env" findstr /r /i /c:"^LLM_PROVIDER=openai" /c:"^OPENAI_API_KEY=" /c:"^LLM_API_KEY=" ".env" >nul && set USE_API=1
if "%USE_API%"=="1" (
    echo [ai] Using the model API from .env - Ollama is not needed.
    python -m gateway.api.llm_health
    goto :run
)

where ollama >nul 2>nul
if errorlevel 1 (
    echo [!] Ollama is not installed: the chat will not answer. Get it at https://ollama.com
) else (
    ollama list | findstr /b /i "%OLLAMA_MODEL%" >nul
    if errorlevel 1 (
        echo [setup] Downloading model %OLLAMA_MODEL% ...
        ollama pull %OLLAMA_MODEL%
    )
)

:run
echo.
echo  Gateway is starting: http://localhost:8000   (API: http://localhost:8000/docs)
echo  Phone / jury: VS Code - Ports - 8000 - Port Visibility: Public, open the forwarded address.
echo  Check: http://localhost:8000/api/health  -  llm_ready must be true for the chat.
echo.
python run.py
goto :eof

:fail
echo [!] Setup failed. Send the text above to the server owner.
pause
