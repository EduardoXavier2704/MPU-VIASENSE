@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Ambiente Python do ViaSense nao encontrado nesta pasta.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" "abrir_viasense.py"
if errorlevel 1 pause
