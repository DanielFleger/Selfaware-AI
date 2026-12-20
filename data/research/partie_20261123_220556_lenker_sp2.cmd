@echo off
set SHC_INSTANZ=team-liga
set SHC_SPIELER=2
set SHC_PARTNER=ja
set PYTHONPATH=C:\Users\danie\Desktop\Games\Stronghold_Crusader\Stronghold Crusader Modding\Tools\Selfaware-AI\src
set SAMURAI_RECHENZEIT_NUR_MELDEN=1
"C:\Users\danie\AppData\Local\Programs\Python\Python311\python.exe" -u -m selfaware.runtime.live.erstes_spiel aufstellung=lobby_wie_partie34 > "C:\Users\danie\Desktop\Games\Stronghold_Crusader\Stronghold Crusader Modding\Tools\Selfaware-AI\data\research\partie_20261123_220556_lenker_sp2.txt" 2>&1
echo LENKER-ENDE Rueckgabe %ERRORLEVEL% >> "C:\Users\danie\Desktop\Games\Stronghold_Crusader\Stronghold Crusader Modding\Tools\Selfaware-AI\data\research\partie_20261123_220556_lenker_sp2.txt"
