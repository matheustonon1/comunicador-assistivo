@echo off
rem ======================================================================
rem  Abre o Comunicador Assistivo com dois cliques, sem precisar do VS Code.
rem  Na primeira vez: cria um ambiente Python so para o projeto (.venv),
rem  instala as bibliotecas e treina o modelo. Depois, abre direto.
rem  Precisa do Python 3.9 ou mais novo: https://www.python.org/downloads/
rem ======================================================================
cd /d "%~dp0"
title Comunicador Assistivo

set "PY=python"
where py >nul 2>nul && set "PY=py -3"
%PY% --version >nul 2>nul || goto sem_python

if exist ".venv\Scripts\pythonw.exe" goto treinar
echo Primeira vez: preparando o ambiente. Isso leva alguns minutos...
%PY% -m venv .venv || goto erro
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto erro

:treinar
if exist "modelo_arvore.json" goto abrir
echo Gerando os dados e treinando a arvore de decisao...
".venv\Scripts\python.exe" gerar_dados.py || goto erro
".venv\Scripts\python.exe" treinar_modelo.py || goto erro

:abrir
start "" ".venv\Scripts\pythonw.exe" comunicador.py
exit /b 0

:sem_python
echo.
echo Python nao encontrado neste computador.
echo Instale em https://www.python.org/downloads/ e marque a opcao
echo "Add python.exe to PATH" durante a instalacao. Depois, abra de novo.
echo.
echo Ou use a versao pronta, que nao precisa de Python:
echo https://github.com/matheustonon1/comunicador-assistivo/releases/latest
echo.
pause
exit /b 1

:erro
echo.
echo Algo deu errado. Leia a mensagem acima.
echo Para recomecar do zero, apague a pasta .venv e abra de novo.
pause
exit /b 1
