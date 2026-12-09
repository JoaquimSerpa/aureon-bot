@echo off
chcp 65001 >nul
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
for %%F in (painel.py.novo main.py.novo) do (
  if not exist %%F (
    echo Erro: nao consegui baixar %%F. Verifique sua internet e tente de novo.
    echo Seus arquivos antigos nao foram apagados.
    pause
    exit /b 1
  )
  findstr /C:"404: Not Found" %%F >nul && (
    echo Erro: o GitHub devolveu 404 ao baixar %%F.
    echo Seus arquivos antigos nao foram apagados.
    del %%F
    pause
    exit /b 1
  )
)
for /f %%A in ('powershell -command "(Get-Item painel.py.novo).Length"') do set TAM_PAINEL=%%A
for /f %%A in ('powershell -command "(Get-Item main.py.novo).Length"') do set TAM_MAIN=%%A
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
pause
