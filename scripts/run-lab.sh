#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jamie Rowe
# SPDX-License-Identifier: MIT
# The whole patching cycle, start to finish. Everything it proves lands in evidence/.
set -euo pipefail
cd "$(dirname "$0")/.."
export EVIDENCE=${EVIDENCE:-$PWD/evidence}
change=$EVIDENCE/change.json
lab() { python3 -m patchlab --evidence "$EVIDENCE" "$@"; }
step() { printf '\n\033[1;36m=== %s ===\033[0m\n' "$1"; }
play() { ansible-playbook "$@" -e "evidence_dir=$EVIDENCE"; }

rm -rf "$EVIDENCE"; mkdir -p "$EVIDENCE"
step 'Start six out-of-date servers'
scripts/fleet-up.sh
cp "${LAB_WORK:-.work}/images.txt" "$EVIDENCE/"
lab check core.fleet pass "Six servers running: $(awk '{print "version " $1 " from " $2}' "$EVIDENCE/images.txt" | paste -sd, | sed 's/,/, /g')"

step 'Scan: which advisories is each server missing?'
lab exploited
play playbooks/collect.yml -e stage=before
lab assess before
lab crosscheck before

step 'Raise the change and get it approved'
lab change-open "$change"
lab change-move "$change" Assess 'Scan results attached. Risk reviewed against the servers in scope'
lab change-move "$change" Authorize 'Plans complete: implementation, test and backout'
lab change-move "$change" Scheduled 'Window agreed with the application owner'
lab change-move "$change" Implement 'Window open, work started'

step 'Fix one urgent advisory by hand'
scripts/manual-patch.sh dbay-dev-el9

step 'Patch the fleet: dev, then production one server at a time'
if play playbooks/patch-cycle.yml -e "change_file=$change" 2>&1 | tee "$EVIDENCE/patch-cycle.log"; then
  outcome='Servers patched and healthy. Backout was not needed'
  lab check core.patch_cycle pass 'Dev passed, then production was patched one server at a time with checks before and after'
else
  outcome='Not successful: the cycle stopped at a failed check. Affected server to be backed out'
  lab check core.patch_cycle fail 'The cycle stopped. See patch-cycle.log'
fi

step 'Scan again and compare'
play playbooks/collect.yml -e stage=after
lab assess after
lab crosscheck after
lab change-move "$change" Review 'Fleet scanned again, results compared with the first scan'
lab change-move "$change" Closed "$outcome"
lab change-check "$change"
lab report

step 'Troubleshooting drills'
scripts/drills.sh

step 'Result'
cat "$EVIDENCE/reports/summary.md"
