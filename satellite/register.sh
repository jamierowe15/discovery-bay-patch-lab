#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Runs on the client server. Points it at the Satellite and registers it with the activation key.
set -euo pipefail
name=satellite.dbay.lab
org=${1:?organization label}
rm -f /etc/rhsm-host /etc/pki/entitlement-host   # these make subscription-manager refuse to work in a container
command -v subscription-manager >/dev/null || dnf -y -q install subscription-manager
mkdir -p /etc/rhsm/ca
curl -fsSk "https://$name/pub/katello-server-ca.crt" -o /etc/rhsm/ca/katello-server-ca.pem
subscription-manager config --server.hostname=$name --server.port=443 --server.prefix=/rhsm \
  --rhsm.baseurl=https://$name/pulp/content --rhsm.repo_ca_cert=/etc/rhsm/ca/katello-server-ca.pem \
  --rhsm.package_profile_on_trans=1 --rhsm.manage_repos=1
subscription-manager register --org="$org" --activationkey=el9-dev --force
mkdir -p /root/public-repos   # from now on, only Satellite content
find /etc/yum.repos.d -name 'almalinux*.repo' -exec mv -t /root/public-repos {} +
subscription-manager repos --enable='*'
dnf -q makecache
dnf uploadprofile --force-upload || true
subscription-manager identity
