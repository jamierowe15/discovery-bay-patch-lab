#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Six faults that stop real patching. Each drill breaks a server, proves the symptom, fixes it, proves the fix.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
evidence=${EVIDENCE:-evidence}
mkdir -p "$evidence/drills"
hosts=(dbay-dev-el8 dbay-dev-el9 dbay-dev-el10)
only='--disablerepo=* --enablerepo=practice'

on() { docker exec "$host" bash -c "$1" 2>&1; }          # run on the server
show() { printf '\n$ %s\n' "$1" >> "$log"; on "$1" | tee -a "$log"; }   # run, and keep it in the transcript
say() { printf '\n## %s\n' "$1" >> "$log"; }
installed() { on "rpm -q $1" | tr -d '\r'; }

start() {
  drill=$1; log="$evidence/drills/$drill.txt"; good=0; bad=(); : > "$log"
}
expect() { # expect "what" command...
  local what=$1; shift
  if "$@" > /dev/null 2>&1; then echo "[ok] $host: $what" >> "$log"
  else echo "[FAILED] $host: $what" >> "$log"; failed+=("$what"); fi
}
finish_host() { if ((${#failed[@]})); then bad+=("$host: ${failed[*]}"); else good=$((good + 1)); fi; }
finish() {
  local result=pass; ((good == ${#hosts[@]})) || result=fail
  python3 -m patchlab --evidence "$evidence" check "core.drill_$drill" $result \
    "${2:-Broken, diagnosed and fixed} on $good of ${#hosts[@]} major versions${bad:+. Problem: ${bad[*]}}"
}

for host in "${hosts[@]}"; do scripts/practice-repo.sh off "$host"; scripts/practice-repo.sh on "$host"; done

start repository
for host in "${hosts[@]}"; do failed=(); printf '\n# %s\n' "$host" >> "$log"
  on "sed -i 's|/opt/practice/main|/opt/practice/moved|' /etc/yum.repos.d/practice.repo" >/dev/null
  say 'Symptom'; out=$(show "dnf $only clean all; dnf $only makecache")
  expect 'dnf reports that the metadata cannot be downloaded' grep -qi 'repomd.xml' <<< "$out"
  say 'Diagnosis: the address in the repo file does not exist'
  show 'grep baseurl /etc/yum.repos.d/practice.repo; ls /opt/practice' >/dev/null
  say 'Fix'; show "sed -i 's|/opt/practice/moved|/opt/practice/main|' /etc/yum.repos.d/practice.repo && dnf $only makecache" >/dev/null
  expect 'the repository answers again' on "dnf -q $only makecache"
  finish_host
done; finish

start gpgkey
for host in "${hosts[@]}"; do failed=(); printf '\n# %s\n' "$host" >> "$log"
  on "rpm -qa gpg-pubkey --qf '%{NAME}-%{VERSION}-%{RELEASE} %{SUMMARY}\n' | awk '/Discovery Bay/{print \$1}' | xargs -r rpm -e
      sed -i 's|RPM-GPG-KEY-dbay|RPM-GPG-KEY-old|' /etc/yum.repos.d/practice.repo" >/dev/null
  say 'Symptom'; out=$(show "dnf -y $only install harbour-tls-1.0-1")
  expect 'dnf refuses the package' grep -qiE 'gpg|public key|signature' <<< "$out"
  expect 'nothing was installed' grep -q 'not installed' <<< "$(installed harbour-tls)"
  say 'Diagnosis: the signing key is not on the server and the repo file points to a missing file'
  show 'grep gpgkey /etc/yum.repos.d/practice.repo; ls /opt/practice' >/dev/null
  say 'Fix: import the right key. Turning gpgcheck off would hide the problem and is never the answer'
  show "sed -i 's|RPM-GPG-KEY-old|RPM-GPG-KEY-dbay|' /etc/yum.repos.d/practice.repo; rpm --import /opt/practice/RPM-GPG-KEY-dbay; dnf -y $only install harbour-tls-1.0-1" >/dev/null
  expect 'the package is installed' grep -q '1.0-1' <<< "$(installed harbour-tls)"
  finish_host
done; finish

start dependency
for host in "${hosts[@]}"; do failed=(); printf '\n# %s\n' "$host" >> "$log"
  on "dnf -y -q $only install harbour-agent" >/dev/null
  say 'Symptom: a vendor agent insists on the vulnerable library'
  out=$(show "dnf -y $only upgrade harbour-tls-1.0-3")
  expect 'dnf reports the conflict' grep -q 'harbour-tls = 1.0-1' <<< "$out"
  expect 'the library is still old' grep -q '1.0-1' <<< "$(installed harbour-tls)"
  say 'Diagnosis'; show 'rpm -q --whatrequires harbour-tls; rpm -q --requires harbour-agent | grep harbour' >/dev/null
  say 'Fix: take the newer agent from the vendor repository in the same transaction'
  show "dnf -y $only --enablerepo=practice-vendor upgrade harbour-agent harbour-tls" >/dev/null
  expect 'the library is patched' grep -q '1.0-3' <<< "$(installed harbour-tls)"
  expect 'the agent moved with it' grep -q '2.1-1' <<< "$(installed harbour-agent)"
  finish_host
done; finish

start exclude
for host in "${hosts[@]}"; do failed=(); printf '\n# %s\n' "$host" >> "$log"
  on "dnf -y -q $only remove harbour-agent; dnf -y -q $only downgrade harbour-tls-1.0-1
      cp /etc/dnf/dnf.conf /tmp/dnf.conf.bak; echo 'exclude=harbour-tls' >> /etc/dnf/dnf.conf" >/dev/null
  say 'Symptom: dnf says there is nothing to do, but the scanner still reports the server'
  out=$(show "dnf -y $only upgrade")
  expect 'dnf claims it is finished' grep -q 'Nothing to do' <<< "$out"
  expect 'the library is still old' grep -q '1.0-1' <<< "$(installed harbour-tls)"
  say 'Diagnosis: a forgotten exclude line hides the update'
  out=$(show "grep -rn '^exclude' /etc/dnf/dnf.conf /etc/yum.repos.d; dnf -q $only --disableexcludes=all check-update")
  expect 'the hidden update shows once excludes are ignored' grep -q '1.0-3' <<< "$out"
  say 'Fix'; show "sed -i '/^exclude=harbour-tls/d' /etc/dnf/dnf.conf && dnf -y $only upgrade harbour-tls" >/dev/null
  expect 'the library is patched' grep -q '1.0-3' <<< "$(installed harbour-tls)"
  finish_host
done; finish

start rollback
for host in "${hosts[@]}"; do failed=(); printf '\n# %s\n' "$host" >> "$log"
  on "dnf -y -q $only install harbour-config-1.0-1; systemctl restart harbour; sleep 1" >/dev/null
  say 'Symptom: the update installs cleanly but the application turns unhealthy'
  show "dnf -y $only upgrade harbour-config; systemctl restart harbour; sleep 2" >/dev/null
  out=$(show "curl -s -o /dev/null -w '%{http_code}' localhost:8080; echo")
  expect 'the post-check catches it' grep -q 503 <<< "$out"
  say 'Diagnosis: the last transaction changed the setting'
  show 'dnf history info last | tail -8; cat /etc/harbour/health.conf' >/dev/null
  say 'Fix: undo exactly that transaction'
  show "dnf -y $only history undo last; systemctl restart harbour; sleep 2" >/dev/null
  expect 'the old version is back' grep -q '1.0-1' <<< "$(installed harbour-config)"
  expect 'the application is healthy' on 'curl -sf localhost:8080'
  finish_host
done; finish "" "Bad update caught and rolled back"

start gate
# The same roles that patch the fleet must stop when an update breaks the application.
host=dbay-dev-el9; hosts=(dbay-dev-el9); failed=()
cat > "$evidence/drills/.gate.yml" <<'PLAY'
- name: Patch with a faulty update waiting
  hosts: dbay-dev-el9
  vars: { patch_scope: full, health_retries: 2 }
  roles: [precheck, patch, postcheck]
PLAY
on "sed -i 's/^enabled=1/enabled=0/' /etc/yum.repos.d/*.repo; sed -i '0,/enabled=0/s//enabled=1/' /etc/yum.repos.d/practice.repo" >/dev/null
ansible-playbook "$evidence/drills/.gate.yml" > "$log" 2>&1; code=$?
expect 'the playbook stopped' test $code -ne 0
expect 'because the server got worse' grep -q 'worse than before patching' "$log"
rm -f "$evidence/drills/.gate.yml"
finish_host
if ((good)); then result=pass; else result=fail; fi
python3 -m patchlab --evidence "$evidence" check core.drill_gate $result "Post-check stopped the automation when an update made the application unhealthy"

for host in dbay-dev-el8 dbay-dev-el9 dbay-dev-el10; do scripts/practice-repo.sh off "$host"; done
exit 0
