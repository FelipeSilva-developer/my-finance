@echo off
rem Inicia o Contas em Dia.
rem Sem argumento: acessível só neste notebook (http://127.0.0.1:5005).
rem Com o IP interno do notebook: acessível pela rede de casa, ex.:  iniciar.bat 192.168.0.20
cd /d "%~dp0"
if "%~1"=="" (
  set MYFINANCE_HOST=127.0.0.1
) else (
  set MYFINANCE_HOST=%~1
)
py -3 run.py
pause
