@echo off
title CORREOS // app local
cd /d "%~dp0"
python "app\servidor.py"
if errorlevel 1 (
  echo.
  echo No se pudo arrancar. Comprueba que Python esta instalado: python --version
  pause
)
