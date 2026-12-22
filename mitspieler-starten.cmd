@echo off
rem Startet das Lesetool in einem eigenen Fenster. Fenster schliessen = beenden.
cd /d "%~dp0"
start "Phasmo Lesetool" cmd /k python phasmo_reader.py
