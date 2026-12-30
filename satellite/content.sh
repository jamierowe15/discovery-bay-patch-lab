#!/usr/bin/env bash
# Runs inside the virtual machine. Product > repositories > content view > lifecycle > activation key.
set -euo pipefail
org=(--organization 'Discovery Bay')
cdn=https://cdn-ubi.redhat.com/content/public/ubi/dist/ubi9/9/x86_64
hammer product create "${org[@]}" --name 'RHEL 9 UBI'
for repo in baseos appstream; do
  # on_demand: metadata now, packages only when a server asks for them
  hammer repository create "${org[@]}" --product 'RHEL 9 UBI' --name "$repo" --content-type yum \
    --url "$cdn/$repo/os" --download-policy on_demand
  hammer repository synchronize "${org[@]}" --product 'RHEL 9 UBI' --name "$repo"
done
hammer lifecycle-environment create "${org[@]}" --name Dev --prior Library
hammer lifecycle-environment create "${org[@]}" --name Prod --prior Dev
hammer content-view create "${org[@]}" --name 'RHEL 9 Servers'
for repo in baseos appstream; do
  hammer content-view add-repository "${org[@]}" --name 'RHEL 9 Servers' --product 'RHEL 9 UBI' --repository "$repo"
done
hammer content-view publish "${org[@]}" --name 'RHEL 9 Servers' --description 'Monthly patch set'
hammer content-view version promote "${org[@]}" --content-view 'RHEL 9 Servers' --version 1.0 \
  --to-lifecycle-environment Dev
label=$(hammer --output json content-view info "${org[@]}" --name 'RHEL 9 Servers' | python3 -c 'import json,sys; print(json.load(sys.stdin)["Label"])')
hammer activation-key create "${org[@]}" --name rhel9-dev --lifecycle-environment Dev \
  --content-view 'RHEL 9 Servers' --unlimited-hosts ||
  hammer activation-key create "${org[@]}" --name rhel9-dev --content-view-environments "Dev/$label" --unlimited-hosts
hammer repository list "${org[@]}"
hammer content-view version list "${org[@]}" --content-view 'RHEL 9 Servers'
