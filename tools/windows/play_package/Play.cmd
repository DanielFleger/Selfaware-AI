@echo off
set SHC_INSTANZ=vanilla
set SAMURAI_LOGS=%~dp0logs
py -3 "%~dp0Selfaware-AI\ai\run.py" %*
pause
