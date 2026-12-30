#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# practice-repo.sh on|off SERVER   adds or removes the practice repository on one server
set -euo pipefail
work=${LAB_WORK:-$(cd "$(dirname "$0")/.." && pwd)/.work}
action=$1 host=$2
if [[ $action == off ]]; then
  docker exec "$host" sh -c 'dnf -q -y remove "harbour-*" >/dev/null 2>&1
    rm -rf /opt/practice /etc/yum.repos.d/practice.repo; dnf -q clean all >/dev/null 2>&1; systemctl restart harbour'
  exit
fi
docker cp -q "$work/practice" "$host:/opt/practice"
docker exec -i "$host" sh -c 'cat > /etc/yum.repos.d/practice.repo; rpm --import /opt/practice/RPM-GPG-KEY-dbay' <<'REPO'
[practice]
name=Practice packages
baseurl=file:///opt/practice/main
gpgcheck=1
gpgkey=file:///opt/practice/RPM-GPG-KEY-dbay
enabled=1

[practice-vendor]
name=Practice vendor packages
baseurl=file:///opt/practice/vendor
gpgcheck=1
gpgkey=file:///opt/practice/RPM-GPG-KEY-dbay
enabled=0
REPO
