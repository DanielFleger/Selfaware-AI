@echo off
setlocal
if not exist "%~dp0VillageStudio\lib\instanzen.json" (
    echo SamurAI is not installed yet. Please run Install.cmd first.
    pause
    exit /b 1
)
set "SHC_INSTANZ=vanilla"
set "SAMURAI_LOGS=%~dp0logs"
py -3 "%~dp0Selfaware-AI\ai\run.py" %*
pause
