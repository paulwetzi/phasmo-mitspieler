@echo off
rem Starts the memory reader in its own window. Close the window to stop it.
cd /d "%~dp0"
start "Phasmo reader" cmd /k python phasmo_reader.py
