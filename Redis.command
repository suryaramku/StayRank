#!/bin/zsh
set -eu
cd "$(dirname "$0")"
umask 077
mkdir -p data/redis
exec redis-server --port 0 --unixsocket "$PWD/data/redis/cache.sock" --unixsocketperm 700 \
  --save '' --appendonly no --maxmemory 64mb --maxmemory-policy allkeys-lru
