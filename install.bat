@echo off
:: =============================================================================
:: Trading Trainer Platform — Setup Script (Windows)
:: =============================================================================
:: Uso: clique duas vezes em install.bat  OU  execute no Prompt de Comando
::
:: O que faz:
::   1. Verifica Python 3.9+
::   2. Cria ambiente virtual em .venv\
::   3. Instala dependências de desenvolvimento (pytest, ruff)
::   4. Valida a instalação rodando: python main.py info
:: =============================================================================

setlocal enabledelayedexpansion

echo.
echo   ╔══════════════════════════════════════════════╗
echo   ║   Trading Trainer Platform — Instalação      ║
echo   ╚══════════════════════════════════════════════╝
echo.

:: ---------------------------------------------------------------------------
:: 1. Python check
:: ---------------------------------------------------------------------------
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Python nao encontrado. Instale em https://python.org
    pause
    exit /b 1
)
for /f "tokens=*" %%i in ('python --version 2^>^&1') do set PY_VER=%%i
echo [OK] %PY_VER% encontrado.

:: ---------------------------------------------------------------------------
:: 2. Virtual environment
:: ---------------------------------------------------------------------------
set SCRIPT_DIR=%~dp0
set VENV_DIR=%SCRIPT_DIR%.venv
set SYSTEM_DIR=%SCRIPT_DIR%trading-system

if not exist "%VENV_DIR%\" (
    echo [..] Criando ambiente virtual em .venv\ ...
    python -m venv "%VENV_DIR%"
    echo [OK] Ambiente virtual criado.
) else (
    echo [!]  Ambiente virtual ja existe — reutilizando.
)

call "%VENV_DIR%\Scripts\activate.bat"
echo [OK] Ambiente virtual ativado.

:: ---------------------------------------------------------------------------
:: 3. Dependencies
:: ---------------------------------------------------------------------------
if exist "%SYSTEM_DIR%\requirements.txt" (
    echo [..] Instalando dependencias de desenvolvimento...
    pip install --quiet --upgrade pip
    pip install --quiet -r "%SYSTEM_DIR%\requirements.txt"
    echo [OK] Dependencias instaladas.
) else (
    echo [!]  requirements.txt nao encontrado — pulando.
)

:: ---------------------------------------------------------------------------
:: 4. Validate
:: ---------------------------------------------------------------------------
echo [..] Validando instalacao...
cd /d "%SYSTEM_DIR%"
python main.py info

echo.
echo [OK] Instalacao concluida!
echo.
echo   Para usar:
echo     .venv\Scripts\activate
echo     cd trading-system
echo     python main.py simulate
echo     python main.py session
echo     python main.py backtest
echo.
pause
