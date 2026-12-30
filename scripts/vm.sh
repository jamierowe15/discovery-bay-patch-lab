#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Helpers for virtual machines on the GitHub runner. Meant to be sourced.
VM_DIR=${LAB_WORK:-$PWD/.work}/vm
VM_KEY=$VM_DIR/key
SSH_OPTIONS=(-i "$VM_KEY" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
             -o ConnectTimeout=5 -o ServerAliveInterval=30 -o ServerAliveCountMax=20)

vm_prepare() {
  mkdir -p "$VM_DIR"
  [[ -e /dev/kvm ]] || { echo 'This machine has no /dev/kvm, so it cannot run virtual machines' >&2; return 1; }
  sudo chmod 666 /dev/kvm
  sudo apt-get update -qq
  sudo apt-get install -y -qq qemu-system-x86 qemu-utils cloud-image-utils >/dev/null
  [[ -f $VM_KEY ]] || ssh-keygen -q -t ed25519 -N '' -f "$VM_KEY"
}

# vm_image FOLDER_URL [NAME_PATTERN]: downloads the image and checks it against the published checksum
vm_image() {
  local url=$1 pattern=$2 name
  name=$(curl -fsSL --retry 3 "$url/" | grep -oE "$pattern" | sort -u | tail -1) || return 1
  [[ -n $name ]] || return 1
  curl -fsSL --retry 3 -o "$VM_DIR/$name" "$url/$name" || return 1
  curl -fsSL --retry 3 -o "$VM_DIR/CHECKSUM" "$url/CHECKSUM" || return 1
  local wanted actual
  wanted=$(grep -F "$name" "$VM_DIR/CHECKSUM" | grep -oE '[0-9a-f]{64}' | head -1)
  actual=$(sha256sum "$VM_DIR/$name" | cut -d' ' -f1)
  [[ -n $wanted && $wanted == "$actual" ]] || { echo "Checksum of $name does not match" >&2; return 1; }
  echo "$VM_DIR/$name"
}

# vm_start NAME IMAGE MEMORY_MB CPUS DISK SSH_PORT [EXTRA_FORWARD]
vm_start() {
  local name=$1 image=$2 memory=$3 cpus=$4 disk=$5 port=$6 forward=${7:-}
  qemu-img create -q -f qcow2 -F qcow2 -b "$image" "$VM_DIR/$name.qcow2" "$disk"
  cat > "$VM_DIR/$name-user.yml" <<CONFIG
#cloud-config
hostname: $name
ssh_authorized_keys:
  - $(cat "$VM_KEY.pub")
CONFIG
  printf 'instance-id: %s\nlocal-hostname: %s\n' "$name" "$name" > "$VM_DIR/$name-meta.yml"
  cloud-localds "$VM_DIR/$name-seed.img" "$VM_DIR/$name-user.yml" "$VM_DIR/$name-meta.yml"
  sudo qemu-system-x86_64 -name "$name" -enable-kvm -cpu host -m "$memory" -smp "$cpus" -display none -daemonize \
    -drive "file=$VM_DIR/$name.qcow2,if=virtio,cache=unsafe" \
    -drive "file=$VM_DIR/$name-seed.img,if=virtio,format=raw" \
    -nic "user,model=virtio-net-pci,hostfwd=tcp:127.0.0.1:$port-:22$forward" \
    -serial "file:$VM_DIR/$name-console.log" -pidfile "$VM_DIR/$name.pid"
}

vm_ssh() { local port=$1; shift; ssh "${SSH_OPTIONS[@]}" -p "$port" almalinux@127.0.0.1 "$@"; }

vm_wait() { # vm_wait PORT [BOOT_ID_THAT_MUST_BE_GONE]
  local now
  for _ in $(seq 90); do
    now=$(vm_ssh "$1" cat /proc/sys/kernel/random/boot_id 2>/dev/null) || true
    [[ -n $now && $now != "${2:-}" ]] && return 0
    sleep 5
  done
  echo 'The virtual machine did not answer in time' >&2; sudo tail -30 "$VM_DIR"/*-console.log >&2; return 1
}

vm_reboot() {
  local old; old=$(vm_ssh "$1" cat /proc/sys/kernel/random/boot_id)
  vm_ssh "$1" sudo systemctl reboot || true
  vm_wait "$1" "$old"
}
