#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="$ROOT_DIR/.venv"
INSTALL_SYSTEM_DEPS=0
RUN_MIGRATIONS=0
START_API=0
START_WORKER=0

usage() {
  cat <<'EOF'
Bootstrap hybrid local development for organizational-rag.

What it does:
  - starts Docker infra: mysql, redis, neo4j
  - creates/uses .venv
  - installs Python dependencies locally
  - optionally installs macOS system dependencies via Homebrew
  - optionally runs Alembic migrations

Usage:
  ./scripts/bootstrap-local.sh [options]

Options:
  --install-system-deps   Install macOS dependencies with Homebrew
  --migrate               Run alembic upgrade head
  --start-api             Start FastAPI after bootstrap
  --start-worker          Start Dramatiq worker after bootstrap
  -h, --help              Show this help

Examples:
  ./scripts/bootstrap-local.sh
  ./scripts/bootstrap-local.sh --install-system-deps --migrate
  ./scripts/bootstrap-local.sh --migrate --start-api
EOF
}

log() {
  printf "\n[%s] %s\n" "$(date '+%H:%M:%S')" "$*"
}

have_cmd() {
  command -v "$1" >/dev/null 2>&1
}

need_cmd() {
  if ! have_cmd "$1"; then
    echo "Error: required command not found: $1" >&2
    exit 1
  fi
}

brew_install_if_missing() {
  local pkg="$1"
  if brew list "$pkg" >/dev/null 2>&1; then
    log "brew package already installed: $pkg"
  else
    log "Installing brew package: $pkg"
    brew install "$pkg"
  fi
}

brew_install_cask_if_missing() {
  local cask="$1"
  if brew list --cask "$cask" >/dev/null 2>&1; then
    log "brew cask already installed: $cask"
  else
    log "Installing brew cask: $cask"
    brew install --cask "$cask"
  fi
}

wait_for_port() {
  local host="$1"
  local port="$2"
  local name="$3"
  local retries="${4:-60}"

  for ((i=1; i<=retries; i++)); do
    if python3 - <<PY >/dev/null 2>&1
import socket
s = socket.socket()
s.settimeout(1)
try:
    s.connect(("$host", $port))
    ok = True
except Exception:
    ok = False
finally:
    s.close()
raise SystemExit(0 if ok else 1)
PY
    then
      log "$name is reachable on $host:$port"
      return 0
    fi
    sleep 2
  done

  echo "Error: timed out waiting for $name on $host:$port" >&2
  exit 1
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --install-system-deps)
      INSTALL_SYSTEM_DEPS=1
      shift
      ;;
    --migrate)
      RUN_MIGRATIONS=1
      shift
      ;;
    --start-api)
      START_API=1
      shift
      ;;
    --start-worker)
      START_WORKER=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage
      exit 1
      ;;
  esac
done

cd "$ROOT_DIR"

need_cmd docker
need_cmd python3

if ! docker info >/dev/null 2>&1; then
  echo "Error: Docker daemon is not reachable." >&2
  echo "If you use Colima, start it first: colima start" >&2
  exit 1
fi

if [[ "$INSTALL_SYSTEM_DEPS" -eq 1 ]]; then
  need_cmd brew

  log "Checking Xcode Command Line Tools"
  if ! xcode-select -p >/dev/null 2>&1; then
    echo "Xcode Command Line Tools are required." >&2
    echo "Run: xcode-select --install" >&2
    exit 1
  fi

  brew_install_if_missing python@3.12
  brew_install_if_missing pkg-config
  brew_install_if_missing mysql-client
  brew_install_if_missing tesseract
  brew_install_if_missing imagemagick
  brew_install_if_missing poppler
  brew_install_cask_if_missing libreoffice
fi

log "Starting Docker infra: mysql, redis, neo4j"
docker compose up -d mysql redis neo4j

wait_for_port 127.0.0.1 3306 "MySQL"
wait_for_port 127.0.0.1 6379 "Redis"
wait_for_port 127.0.0.1 7687 "Neo4j Bolt"

PYTHON_BIN=""
if have_cmd python3.12; then
  PYTHON_BIN="$(command -v python3.12)"
elif [[ -x "/opt/homebrew/bin/python3.12" ]]; then
  PYTHON_BIN="/opt/homebrew/bin/python3.12"
else
  PYTHON_BIN="$(command -v python3)"
fi

log "Using Python: $PYTHON_BIN"

if [[ ! -d "$VENV_DIR" ]]; then
  log "Creating virtual environment at $VENV_DIR"
  "$PYTHON_BIN" -m venv "$VENV_DIR"
else
  log "Using existing virtual environment at $VENV_DIR"
fi

# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

log "Upgrading pip/setuptools/wheel"
python -m pip install -U pip setuptools wheel

log "Installing project dependencies"
pip install -e ".[dev]"

if [[ "$RUN_MIGRATIONS" -eq 1 ]]; then
  log "Running Alembic migrations"
  alembic upgrade head
fi

cat <<EOF

Bootstrap complete.

Next steps:
  1) Activate the virtualenv:
     source "$VENV_DIR/bin/activate"

  2) Start the API:
     uvicorn organizational_rag.api.main:app --reload --host 0.0.0.0 --port 8000

  3) Start the worker:
     dramatiq organizational_rag.workers.actors

Infra endpoints:
  - API (when started): http://localhost:8000
  - Neo4j Browser:      http://localhost:7474
  - Neo4j Bolt:         bolt://localhost:7687
  - MySQL:              localhost:3306
  - Redis:              localhost:6379

Useful commands:
  docker compose ps
  docker compose logs -f neo4j
  docker compose stop mysql redis neo4j
EOF

if [[ "$START_API" -eq 1 && "$START_WORKER" -eq 1 ]]; then
  echo "Note: start API and worker in separate terminals. Choose one --start-* option at a time." >&2
  exit 1
fi

if [[ "$START_API" -eq 1 ]]; then
  log "Starting FastAPI"
  exec uvicorn organizational_rag.api.main:app --reload --host 0.0.0.0 --port 8000
fi

if [[ "$START_WORKER" -eq 1 ]]; then
  log "Starting Dramatiq worker"
  exec dramatiq organizational_rag.workers.actors
fi
