#!/bin/zsh
set -eu
cd "$(dirname "$0")"
export STAYRANK_LOCAL_PG=1
exec .venv/bin/python -m src.web
