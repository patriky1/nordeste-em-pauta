@echo off
rem ==========================================================================
rem  Nordeste em Pauta - roda o projeto localmente com a coleta automatica de noticias
rem
rem  Abre duas janelas:
rem    "Nordeste em Pauta - Backend"  : Django em http://localhost:8000 (coleta a cada 40 min)
rem    "Nordeste em Pauta - Frontend" : React  em http://localhost:5173
rem  e abre o site no navegador. Para parar, feche as duas janelas.
rem ==========================================================================
setlocal
cd /d "%~dp0"
title Nordeste em Pauta - iniciando

if not exist "backend\venv\Scripts\python.exe" (
    echo [ERRO] Ambiente Python nao encontrado em backend\venv.
    echo        Crie com:  cd backend ^&^& python -m venv venv ^&^& venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

where npm >nul 2>nul
if errorlevel 1 (
    echo [ERRO] Node.js/npm nao encontrado. Instale em https://nodejs.org e tente de novo.
    pause
    exit /b 1
)

echo Atualizando o banco de dados...
pushd backend
venv\Scripts\python.exe manage.py migrate --noinput
if errorlevel 1 (
    popd
    echo [ERRO] Falha ao aplicar as migracoes. Veja a mensagem acima.
    pause
    exit /b 1
)
popd

if not exist "frontend\node_modules" (
    echo Instalando dependencias do frontend - so na primeira vez...
    pushd frontend
    call npm install
    popd
)

echo Iniciando backend e frontend...
start "Nordeste em Pauta - Backend" /d "%~dp0backend" cmd /k venv\Scripts\python.exe manage.py runserver
start "Nordeste em Pauta - Frontend" /d "%~dp0frontend" cmd /k npm run dev

echo Aguardando o site subir...
timeout /t 6 /nobreak >nul
start "" http://localhost:5173

echo.
echo  Site:   http://localhost:5173
echo  API:    http://localhost:8000/api/
echo  Admin:  http://localhost:8000/django-admin/
echo.
echo  A coleta de noticias roda sozinha na janela "Nordeste em Pauta - Backend"
echo  (ao iniciar, se a ultima tiver mais de 40 min, e depois a cada 40 min).
echo  Para parar o projeto, feche as janelas "Nordeste em Pauta - Backend" e "Nordeste em Pauta - Frontend".
echo.
timeout /t 15
