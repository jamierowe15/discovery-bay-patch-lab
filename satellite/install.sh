#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Runs inside the virtual machine. Installs Foreman with Katello, the open-source projects behind Red Hat Satellite.
set -euo pipefail
password=${1:?admin password}
foreman=${2:-3.19} katello=${3:-4.21}
name=satellite.dbay.lab
hostnamectl set-hostname $name
echo "$(hostname -I | awk '{print $1}') $name satellite" >> /etc/hosts
fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap -q /swapfile && swapon /swapfile
dnf -y -q install "https://yum.theforeman.org/releases/$foreman/el9/x86_64/foreman-release.rpm" \
  "https://yum.theforeman.org/katello/$katello/katello/el9/x86_64/katello-repos-latest.rpm" \
  https://yum.voxpupuli.org/openvox8-release-el-9.noarch.rpm
dnf -y -q upgrade
dnf -y -q install foreman-installer-katello
foreman-installer --scenario katello --tuning development \
  --foreman-initial-admin-username admin --foreman-initial-admin-password "$password" \
  --foreman-initial-organization 'Discovery Bay' --foreman-initial-location Jamaica
hammer ping
