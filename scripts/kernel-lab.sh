#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Containers share the host's kernel, so kernel patching needs a real virtual machine.
# Boots an older AlmaLinux 9 (built from the same source as RHEL 9), patches it, reboots into the new kernel,
# falls back to the old kernel, and returns to the new one.
set -euo pipefail
cd "$(dirname "$0")/.."
export EVIDENCE=${EVIDENCE:-$PWD/evidence}/kernel
mkdir -p "$EVIDENCE"
source scripts/vm.sh
lab() { python3 -m patchlab --evidence "$EVIDENCE" "$@"; }
port=2222
vm_prepare

image=
for release in 9.4 9.5 9.6 9.7; do
  if image=$(vm_image "https://repo.almalinux.org/vault/$release/cloud/x86_64/images" \
      "AlmaLinux-9-GenericCloud-$release-[0-9.]+\.x86_64\.qcow2"); then break; fi
  echo "No image for $release, trying the next release"; image=
done
[[ -n $image ]] || { echo 'No older image could be downloaded'; exit 1; }
echo "Starting from $(basename "$image")"
vm_start dbay-vm-el9 "$image" 3072 2 20G $port
vm_wait $port
vm_ssh $port cloud-init status --wait >/dev/null || true

cat > "$VM_DIR/inventory.yml" <<INVENTORY
all:
  hosts:
    dbay-vm-el9:
      ansible_host: 127.0.0.1
      ansible_port: $port
      ansible_user: almalinux
      ansible_become: true
      ansible_ssh_private_key_file: $VM_KEY
      ansible_ssh_common_args: -o UserKnownHostsFile=/dev/null
      app_url: ''
      allow_reboot: true
      patch_scope: full
INVENTORY
play() { ansible-playbook -i "$VM_DIR/inventory.yml" "$@" -e "evidence_dir=$EVIDENCE"; }

old=$(vm_ssh $port uname -r)
play playbooks/collect.yml -e stage=before
lab assess before
if play playbooks/patch-vm.yml; then healthy=pass; else healthy=fail; fi
play playbooks/collect.yml -e stage=after
lab assess after
new=$(vm_ssh $port uname -r)
newest=$(vm_ssh $port "rpm -q kernel-core --qf '%{VERSION}-%{RELEASE}.%{ARCH}\n' | sort -V | tail -1")
if [[ $new != "$old" && $new == "$newest" ]]; then result=pass; else result=fail; fi
lab check kernel.patched $result "Kernel went from $old to $new after a reboot (newest installed: $newest)"
lab check kernel.healthy $healthy "Services, ports and dependencies compared before and after the reboot"

# The fallback: what to do when a server misbehaves on its new kernel.
{
  vm_ssh $port "sudo grubby --info=ALL | grep -E '^(index|kernel)'; sudo grubby --set-default /boot/vmlinuz-$old"
  vm_reboot $port; back=$(vm_ssh $port uname -r); echo "Running after fallback: $back"
  vm_ssh $port "sudo grubby --set-default /boot/vmlinuz-$new"
  vm_reboot $port; again=$(vm_ssh $port uname -r); echo "Running after return: $again"
} > "$EVIDENCE/fallback.txt" 2>&1
cat "$EVIDENCE/fallback.txt"
if [[ $back == "$old" && $again == "$new" ]]; then result=pass; else result=fail; fi
lab check kernel.fallback $result "Fell back to $back, then returned to $again"
