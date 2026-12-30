#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Runs inside the virtual machine. Product > repositories > content view > lifecycle > activation key.
set -euo pipefail
org=(--organization 'Discovery Bay')
mirror=https://repo.almalinux.org/almalinux/9
hammer product create "${org[@]}" --name 'AlmaLinux 9'
for repo in BaseOS AppStream; do
  # on_demand: metadata now, packages only when a server asks for them
  hammer repository create "${org[@]}" --product 'AlmaLinux 9' --name "$repo" --content-type yum \
    --url "$mirror/$repo/x86_64/os/" --download-policy on_demand
  hammer repository synchronize "${org[@]}" --product 'AlmaLinux 9' --name "$repo"
done
hammer lifecycle-environment create "${org[@]}" --name Dev --prior Library
hammer lifecycle-environment create "${org[@]}" --name Prod --prior Dev
hammer content-view create "${org[@]}" --name 'EL9 Servers'
for repo in BaseOS AppStream; do
  hammer content-view add-repository "${org[@]}" --name 'EL9 Servers' --product 'AlmaLinux 9' --repository "$repo"
done
hammer content-view publish "${org[@]}" --name 'EL9 Servers' --description 'Monthly patch set'
hammer content-view version promote "${org[@]}" --content-view 'EL9 Servers' --version 1.0 \
  --to-lifecycle-environment Dev
label=$(hammer --output json content-view info "${org[@]}" --name 'EL9 Servers' | python3 -c 'import json,sys; print(json.load(sys.stdin)["Label"])')
hammer activation-key create "${org[@]}" --name el9-dev --lifecycle-environment Dev \
  --content-view 'EL9 Servers' --unlimited-hosts ||
  hammer activation-key create "${org[@]}" --name el9-dev --content-view-environments "Dev/$label" --unlimited-hosts
hammer repository list "${org[@]}"
hammer content-view version list "${org[@]}" --content-view 'EL9 Servers'
