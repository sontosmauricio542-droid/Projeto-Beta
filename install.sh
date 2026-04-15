#!/usr/bin/env bash
# =============================================================================
# Trading Trainer Platform — Setup Script (Linux / macOS)
# =============================================================================
# Uso:
#   chmod +x install.sh && ./install.sh
#
# O que faz:
#   1. Verifica Python 3.9+
#   2. Cria ambiente virtual em .venv/
#   3. Instala dependências de desenvolvimento (pytest, ruff)
#   4. Valida a instalação rodando: python main.py info
# =============================================================================

set -e

GREEN="\033[0;32m"
YELLOW="\033[1;33m"
RED="\033[0;31m"
RESET="\033[0m"

log()  { echo -e "${GREEN}[✔]${RESET} $1"; }
warn() { echo -e "${YELLOW}[!]${RESET} $1"; }
fail() { echo -e "${RED}[✘]${RESET} $1"; exit 1; }

echo ""
echo "  ╔══════════════════════════════════════════════╗"
echo "  ║   Trading Trainer Platform — Instalação      ║"
echo "  ╚══════════════════════════════════════════════╝"
echo ""

# ---------------------------------------------------------------------------
# 1. Python check
# ---------------------------------------------------------------------------
PYTHON=""
for cmd in python3 python; do
    if command -v "$cmd" &>/dev/null; then
        VERSION=$("$cmd" -c "import sys; print(sys.version_info[:2])")
        if "$cmd" -c "import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)" 2>/dev/null; then
            PYTHON="$cmd"
            break
        fi
    fi
done

[ -z "$PYTHON" ] && fail "Python 3.9+ não encontrado. Instale em https://python.org"
log "Python encontrado: $($PYTHON --version)"

# ---------------------------------------------------------------------------
# 2. Virtual environment
# ---------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"
SYSTEM_DIR="$SCRIPT_DIR/trading-system"

if [ ! -d "$VENV_DIR" ]; then
    log "Criando ambiente virtual em .venv/ ..."
    "$PYTHON" -m venv "$VENV_DIR"
else
    warn "Ambiente virtual já existe em .venv/ — reutilizando."
fi

# Activate
if [ -f "$VENV_DIR/bin/activate" ]; then
    source "$VENV_DIR/bin/activate"
elif [ -f "$VENV_DIR/Scripts/activate" ]; then
    source "$VENV_DIR/Scripts/activate"
fi

log "Ambiente virtual ativado."

# ---------------------------------------------------------------------------
# 3. Dependencies
# ---------------------------------------------------------------------------
if [ -f "$SYSTEM_DIR/requirements.txt" ]; then
    log "Instalando dependências de desenvolvimento..."
    pip install --quiet --upgrade pip
    pip install --quiet -r "$SYSTEM_DIR/requirements.txt"
    log "Dependências instaladas."
else
    warn "requirements.txt não encontrado — pulando instalação de dependências."
fi

# ---------------------------------------------------------------------------
# 4. Validate
# ---------------------------------------------------------------------------
log "Validando instalação..."
cd "$SYSTEM_DIR"
python main.py info

echo ""
log "Instalação concluída!"
echo ""
echo "  Para usar:"
echo "    source .venv/bin/activate"
echo "    cd trading-system"
echo "    python main.py simulate     # simulação de 4 semanas"
echo "    python main.py session      # sessão de trading"
echo "    python main.py backtest     # backtest de estratégia"
echo ""
