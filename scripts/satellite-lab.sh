#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Foreman/Katello in a virtual machine, with one out-of-date server registered to it.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/images.sh
export EVIDENCE=${EVIDENCE:-$PWD/evidence}/satellite
mkdir -p "$EVIDENCE"
source scripts/vm.sh
lab() { python3 -m patchlab --evidence "$EVIDENCE" check "$@"; }
step() { printf '\n\033[1;36m=== %s ===\033[0m\n' "$1"; }
port=2223 client=dbay-sat-el9
sat() { vm_ssh $port sudo "$@"; }
hammer() { printf -v line '%q ' hammer "$@"; vm_ssh $port "sudo $line"; }
on() { docker exec "$client" bash -c "$1"; }

memory=$(awk '/MemTotal/ {print int($2 / 1024)}' /proc/meminfo)
if ((memory < 15000)); then
  echo "::error::This runner has $memory MB of memory and the Satellite track needs 16 GB. GitHub gives that to public repositories."
  exit 1
fi

step 'Virtual machine'
vm_prepare
image=$(vm_image https://repo.almalinux.org/almalinux/9/cloud/x86_64/images 'AlmaLinux-9-GenericCloud-9[0-9.-]+\.x86_64\.qcow2')
vm_start satellite "$image" 12288 4 80G $port ,hostfwd=tcp:0.0.0.0:443-:443
vm_wait $port
vm_ssh $port cloud-init status --wait >/dev/null || true

step 'Install Foreman with Katello (about 20 minutes)'
password=$(openssl rand -hex 12); echo "::add-mask::$password"
if sat bash -s -- "$password" < satellite/install.sh 2>&1 | tee "$EVIDENCE/install.log" | tail -60; then result=pass; else result=fail; fi
sed -i "s/$password/********/g" "$EVIDENCE/install.log"
if [[ $result == pass ]]; then
  detail="Foreman $(sat rpm -q --qf '%{VERSION}' foreman) with Katello $(sat rpm -q --qf '%{VERSION}' katello), all services answer"
else detail='The installer stopped. See install.log'; fi
lab satellite.installed $result "$detail"
[[ $result == pass ]]

step 'Content'
if sat bash -s < satellite/content.sh 2>&1 | tee "$EVIDENCE/content.log"; then result=pass; else result=fail; fi
lab satellite.content $result 'BaseOS and AppStream synced, published as content view version 1.0 and promoted to Dev'
[[ $result == pass ]]

step 'Register an out-of-date server'
docker network inspect dbay >/dev/null 2>&1 || docker network create --subnet 172.30.0.0/24 --gateway 172.30.0.1 dbay >/dev/null
base=$(old_image 9)
build_server 9 "$base" "$(key_address 9)"
docker rm -f $client >/dev/null 2>&1 || true
docker run -d --name $client --hostname $client.dbay.lab --network dbay --add-host satellite.dbay.lab:172.30.0.1 \
  --privileged --cgroupns=private --tmpfs /run --tmpfs /tmp -e container=docker -e SMDEV_CONTAINER_OFF=1 dbay-el9 >/dev/null
sleep 5
org=$(hammer --output json organization info --name 'Discovery Bay' | jq -r .Label)
register() { docker exec -i "$client" bash -s -- "$org" < satellite/register.sh; }
if register 2>&1 | tee "$EVIDENCE/register.log"; then result=pass; else result=fail; fi
lab satellite.registered $result "$client registered with activation key el9-dev"
[[ $result == pass ]]
host=$client.dbay.lab

waiting() { hammer --output json host errata list --host "$host" --per-page 5000 | jq '[.[] | select(.Type | ascii_downcase | startswith("security"))] | length' 2>/dev/null || echo 0; }
wait_until() { # wait_until -gt 0: polls until the count passes the test, for up to ten minutes
  for _ in $(seq 30); do
    count=$(waiting)
    if test "$count" "$1" "$2"; then return 0; fi
    sleep 20
  done
  return 1
}

step 'Which advisories is it missing?'
# Satellite works through the packages for a while, so wait until the count stops moving.
if wait_until -gt 0; then
  result=pass
  for _ in $(seq 15); do last=$count; sleep 30; count=$(waiting); [[ $count == "$last" ]] && break; done
else result=fail; fi
before=$count
lab satellite.errata $result "Satellite lists $before waiting security advisories for $host"
hammer --csv host errata list --host "$host" --per-page 5000 > "$EVIDENCE/errata-before.csv"
hammer --csv host list > "$EVIDENCE/hosts.csv"
# The name of the built-in report differs between versions, so look it up.
hammer --output json report-template list --per-page 1000 > "$EVIDENCE/report-templates.json" || echo '[]' > "$EVIDENCE/report-templates.json"
template=$(jq -r '[.[] | select(.Name | test("applicable.*errata"; "i"))][0].Id // empty' "$EVIDENCE/report-templates.json")
report=$EVIDENCE/applicable-errata-report.csv
source='Built-in report'
if [[ -n $template ]]; then
  sat mkdir -p /root/reports
  hammer report-template generate --id "$template" --report-format csv --path /root/reports 2>&1 | tee "$EVIDENCE/report-messages.txt" || true
  sat sh -c "'cat /root/reports/*'" > "$report" || true
fi
if [[ ! -s $report ]] || (($(wc -l < "$report") < 2)); then
  jq -r '.[].Name' "$EVIDENCE/report-templates.json"
  source='Report from the errata list'
  cp "$EVIDENCE/errata-before.csv" "$report"
fi
rows=$(($(wc -l < "$report") - 1))
if ((rows > 0)); then result=pass; else result=fail; fi
lab satellite.report $result "$source: applicable errata, $rows rows"

step 'Patch it from Satellite content'
on 'dnf -y upgrade && dnf uploadprofile --force-upload' 2>&1 | tee "$EVIDENCE/patch.log" | tail -15 || true
if wait_until -le $((before / 20)); then result=pass; else result=fail; fi
lab satellite.patched $result "Waiting security advisories for $host went from $before to $count"
hammer --csv host errata list --host "$host" --per-page 5000 > "$EVIDENCE/errata-after.csv"
hammer host info --name "$host" > "$EVIDENCE/host-after.txt"

step 'Drill: the server was deleted in Satellite but still thinks it is registered'
{
  hammer host delete --name "$host"
  echo '$ subscription-manager refresh && subscription-manager identity'
  if on 'subscription-manager refresh && subscription-manager identity' 2>&1; then broken=no; else broken=yes; fi
  echo '$ subscription-manager clean, then register again'
  on 'subscription-manager clean' 2>&1
  if register 2>&1; then repaired=yes; else repaired=no; fi
} > "$EVIDENCE/registration-drill.txt" 2>&1
cat "$EVIDENCE/registration-drill.txt"
if [[ $broken == yes && $repaired == yes ]]; then result=pass; else result=fail; fi
lab satellite.registration_drill $result "Stale registration detected: $broken. Repaired with clean and register: $repaired"
