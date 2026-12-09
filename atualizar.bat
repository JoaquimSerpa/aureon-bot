@echo off
setlocal
title Atualizar Aureon Bot
echo ========================================
echo  Atualizando o Aureon Bot...
echo ========================================
echo.
echo Antes de continuar, feche o painel se ele estiver aberto.
echo Aperte Ctrl+C na janela preta do painel e depois
echo aperte qualquer tecla aqui para continuar.
echo.
pause
echo.
echo Baixando painel.py novo...
curl -sL -o painel.py.novo https://raw.githubusercontent.com/JoaquimSerpa/aureon-bot/main/painel.py
echo Baixando main.py novo...
curl -sL -o main.py.novo https://raw.githubusercontent.com/JoaquimSerpa/aureon-bot/main/main.py
echo.
if not exist painel.py.novo (
  echo Erro: nao consegui baixar painel.py. Verifique sua internet e tente de novo.
  echo Seus arquivos antigos nao foram apagados.
  pause
  exit /b 1
)
if not exist main.py.novo (
  echo Erro: nao consegui baixar main.py. Verifique sua internet e tente de novo.
  echo Seus arquivos antigos nao foram apagados.
  pause
  exit /b 1
)
findstr /C:"404: Not Found" painel.py.novo >nul
if not errorlevel 1 (
  echo Erro: o GitHub devolveu 404 ao baixar painel.py.
  echo Seus arquivos antigos nao foram apagados.
  del painel.py.novo main.py.novo
  pause
  exit /b 1
)
findstr /C:"404: Not Found" main.py.novo >nul
if not errorlevel 1 (
  echo Erro: o GitHub devolveu 404 ao baixar main.py.
  echo Seus arquivos antigos nao foram apagados.
  del painel.py.novo main.py.novo
  pause
  exit /b 1
)
for %%A in (painel.py.novo) do set TAM_PAINEL=%%~zA
for %%A in (main.py.novo) do set TAM_MAIN=%%~zA
if %TAM_PAINEL% LSS 10000 (
  echo Erro: painel.py baixado esta muito pequeno (%TAM_PAINEL% bytes). Download falhou.
  echo Seus arquivos antigos nao foram apagados.
  del painel.py.novo main.py.novo
  pause
  exit /b 1
)
if %TAM_MAIN% LSS 10000 (
  echo Erro: main.py baixado esta muito pequeno (%TAM_MAIN% bytes). Download falhou.
  echo Seus arquivos antigos nao foram apagados.
  del painel.py.novo main.py.novo
  pause
  exit /b 1
)
copy /Y painel.py painel.py.bak >nul
copy /Y main.py main.py.bak >nul
move /Y painel.py.novo painel.py >nul
move /Y main.py.novo main.py >nul
echo.
echo ========================================
echo  Atualizado com sucesso!
echo ========================================
echo.
echo Agora vou ligar o painel novo.
echo Nao feche esta janela, ela e o painel.
echo Depois abra no Chrome: http://localhost:8000
echo.
py painel.py
echo.
echo O painel parou. Aperte qualquer tecla para fechar esta janela.
pause
