#!/usr/bin/env bash
# Removes every server and the network.
set -euo pipefail
docker ps -aq --filter network=dbay | xargs -r docker rm -f >/dev/null
docker network rm dbay >/dev/null 2>&1 || true
echo "Fleet removed"
