#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Builds and starts the six servers.
#   FLEET_MODE=real      old AlmaLinux images, patched from AlmaLinux's own repositories (the default)
#   FLEET_MODE=practice  any EL image already on this machine (BASE_8, BASE_9, BASE_10), practice repository only
set -euo pipefail
cd "$(dirname "$0")/.."
mode=${FLEET_MODE:-real}
work=${LAB_WORK:-$PWD/.work}
mkdir -p "$work"

source scripts/images.sh

docker network inspect dbay >/dev/null 2>&1 || docker network create --subnet 172.30.0.0/24 --gateway 172.30.0.1 dbay >/dev/null
if [[ $(stat -fc %T /sys/fs/cgroup) == cgroup2fs ]]; then cgroup=(--cgroupns=private)
else cgroup=(--cgroupns=host -v /sys/fs/cgroup:/sys/fs/cgroup:rw); fi

practice/build.sh "$work/practice"

: > "$work/images.txt"
for version in 8 9 10; do
  if [[ $mode == practice ]]; then name=BASE_$version; base=${!name:-el:$version}; key=
  else base=$(old_image "$version"); key=$(key_address "$version"); fi
  echo "The version $version servers start from $base"
  echo "$version $base" >> "$work/images.txt"
  build_server "$version" "$base" "$key"
done

for host in $(ansible-inventory -i inventory/fleet.yml --list | jq -r '.dev.hosts[], .prod.hosts[]'); do
  docker rm -f "$host" >/dev/null 2>&1 || true
  docker run -d --name "$host" --hostname "$host" --network dbay --privileged "${cgroup[@]}" \
    --tmpfs /run --tmpfs /tmp -e container=docker "dbay-el${host##*el}" >/dev/null
done

for host in $(docker ps --filter network=dbay --format '{{.Names}}'); do
  for _ in $(seq 30); do
    docker exec "$host" systemctl is-active -q harbour 2>/dev/null && break; sleep 2
  done
  docker exec "$host" systemctl is-active -q harbour || { echo "$host did not start"; docker logs "$host" | tail -20; exit 1; }
  if [[ $mode == practice ]]; then
    docker exec "$host" sh -c 'sed -i "s/^enabled=1/enabled=0/" /etc/yum.repos.d/*.repo'
    scripts/practice-repo.sh on "$host"
    docker exec "$host" dnf -q -y install harbour-tls-1.0-1 harbour-config-1.0-1 >/dev/null
  fi
  echo "$host is up: $(docker exec "$host" sh -c '. /etc/os-release; echo "$PRETTY_NAME"')"
done
