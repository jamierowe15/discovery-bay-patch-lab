#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Fixes one advisory by hand, the way you would for a single urgent ticket. Everything typed is kept.
set -euo pipefail
cd "$(dirname "$0")/.."
evidence=${EVIDENCE:-evidence}
host=${1:-dbay-dev-el9}
mkdir -p "$evidence/manual"
log="$evidence/manual/$host.txt"
choice=$(python3 -m patchlab --evidence "$evidence" pick "$host")
read -r advisory package wanted cve <<< "$choice"
: > "$log"
type_it() { printf '\n[root@%s ~]# %s\n' "$host" "$1" | tee -a "$log"; docker exec "$host" bash -c "$1" 2>&1 | tail -"${2:-25}" | tee -a "$log" || true; }

type_it "rpm -q $package"
type_it "dnf -q updateinfo info $advisory" 45
type_it "dnf -q updateinfo list --cve $cve"
type_it "dnf -y upgrade --advisory=$advisory"
type_it "rpm -q $package"
type_it "rpm -q --changelog $package | grep -m3 -i cve || echo 'The changelog names no CVE'"
type_it "systemctl restart harbour; sleep 2; curl -s localhost:8080; echo"

now=$(docker exec "$host" rpm -q --qf '%{EPOCHNUM}:%{VERSION}-%{RELEASE}\n' "$package" | tail -1)
if python3 -m patchlab newer "$now" "$wanted" && docker exec "$host" curl -sf localhost:8080 >/dev/null; then result=pass; else result=fail; fi
python3 -m patchlab --evidence "$evidence" check core.manual_patch $result "$advisory fixed by hand on $host: $package is now $now (needed $wanted)"
