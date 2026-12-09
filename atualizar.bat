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
curl -L -o painel.py https://raw.githubusercontent.com/JoaquimSerpa/aureon-bot/main/painel.py
if errorlevel 1 (
  echo Erro ao baixar painel.py. Verifique sua internet e tente de novo.
  pause
  exit /b 1
)
echo Baixando main.py novo...
curl -L -o main.py https://raw.githubusercontent.com/JoaquimSerpa/aureon-bot/main/main.py
if errorlevel 1 (
  echo Erro ao baixar main.py. Verifique sua internet e tente de novo.
  pause
  exit /b 1
)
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
