#!/bin/zsh
set -eu
cd "$(dirname "$0")"
export STAYRANK_LOCAL_PG=1
if [[ -z "${REDIS_URL:-}" && -S "$PWD/data/redis/cache.sock" ]]; then
  export REDIS_URL="unix://$PWD/data/redis/cache.sock"
fi
exec .venv/bin/python -m src.web
