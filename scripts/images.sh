#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Finds an old AlmaLinux image. Meant to be sourced. AlmaLinux is built to match RHEL, and unlike Red Hat's free
# container repositories, its repositories publish the security advisories that this lab is about.
declare -A OLD_RELEASES=([8]='8.8 8.9 8.10' [9]='9.2 9.3 9.4' [10]='10.0 10.1')

old_image() { # old_image 8|9|10: prints the oldest image that can still be downloaded
  local version=$1 release registry
  for release in ${OLD_RELEASES[$version]} "$version"; do
    for registry in docker.io/library quay.io/almalinuxorg; do
      if docker pull -q "$registry/almalinux:$release" >/dev/null 2>&1; then echo "$registry/almalinux:$release"; return; fi
    done
    echo "  AlmaLinux $release is not available, trying the next one" >&2
  done
  echo "No AlmaLinux $version image could be downloaded" >&2; return 1
}

build_server() { # build_server 8|9|10 BASE_IMAGE [KEY_ADDRESS]
  docker build -q -f fleet/Containerfile --build-arg "BASE=$2" --build-arg "KEY=${3-}" -t "dbay-el$1" fleet >/dev/null
}

key_address() { echo "https://repo.almalinux.org/almalinux/RPM-GPG-KEY-AlmaLinux-$1"; }
