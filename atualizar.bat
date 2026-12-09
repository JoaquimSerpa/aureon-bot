@echo off
setlocal
title Atualizar Aureon Bot
echo ========================================
echo  Atualizando o Aureon Bot...
echo ========================================
echo Antes de continuar, feche o painel se ele estiver aberto.
echo Aperte Ctrl+C na janela preta do painel e depois
echo aperte qualquer tecla aqui para continuar.
pause
echo Baixando painel.py novo...
curl -sL -o painel.py.novo https://raw.githubusercontent.com/JoaquimSerpa/aureon-bot/main/painel.py
echo Baixando main.py novo...
curl -sL -o main.py.novo https://raw.githubusercontent.com/JoaquimSerpa/aureon-bot/main/main.py
if not exist painel.py.novo goto erro_baixar
if not exist main.py.novo goto erro_baixar
for %%A in (painel.py.novo) do set TAM_PAINEL=%%~zA
for %%A in (main.py.novo) do set TAM_MAIN=%%~zA
if %TAM_PAINEL% LSS 10000 goto erro_pequeno
if %TAM_MAIN% LSS 10000 goto erro_pequeno
copy /Y painel.py painel.py.bak >nul
copy /Y main.py main.py.bak >nul
move /Y painel.py.novo painel.py >nul
move /Y main.py.novo main.py >nul
echo ========================================
echo  Atualizado com sucesso!
echo ========================================
echo Agora vou ligar o painel novo.
echo Nao feche esta janela, ela e o painel.
echo Depois abra no Chrome: http://localhost:8000
py painel.py
echo O painel parou. Aperte qualquer tecla para fechar esta janela.
pause
exit /b 0
:erro_baixar
echo Erro: nao consegui baixar os arquivos. Verifique sua internet e tente de novo.
echo Seus arquivos antigos nao foram apagados.
pause
exit /b 1
:erro_pequeno
echo Erro: o arquivo baixado esta muito pequeno. Download falhou.
echo Seus arquivos antigos nao foram apagados.
del painel.py.novo main.py.novo
pause
exit /b 1
