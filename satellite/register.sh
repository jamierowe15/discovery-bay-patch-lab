#!/usr/bin/env bash
# Runs on the client server. Points it at the Satellite and registers it with the activation key.
set -euo pipefail
name=satellite.dbay.lab
org=${1:?organization label}
rm -f /etc/rhsm-host /etc/pki/entitlement-host   # these make subscription-manager refuse to work in a container
command -v subscription-manager >/dev/null || dnf -y -q install subscription-manager
curl -fsSk "https://$name/pub/katello-server-ca.crt" -o /etc/rhsm/ca/katello-server-ca.pem
subscription-manager config --server.hostname=$name --server.port=443 --server.prefix=/rhsm \
  --rhsm.baseurl=https://$name/pulp/content --rhsm.repo_ca_cert=/etc/rhsm/ca/katello-server-ca.pem \
  --rhsm.package_profile_on_trans=1 --rhsm.manage_repos=1
subscription-manager register --org="$org" --activationkey=rhel9-dev --force
[[ -f /etc/yum.repos.d/ubi.repo ]] && mv /etc/yum.repos.d/ubi.repo /root/   # from now on, only Satellite content
subscription-manager repos --enable='*'
dnf -q makecache
dnf uploadprofile --force-upload || true
subscription-manager identity
