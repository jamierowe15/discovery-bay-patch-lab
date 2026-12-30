#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Builds a small signed package repository with known faults. The troubleshooting drills use it, so every
# drill has one right answer. The package names and advisory ids are invented.
set -euo pipefail
out=${1:?usage: build.sh OUTPUT_FOLDER}
GPG_TTY=
export GPG_TTY
rm -rf "$out"; mkdir -p "$out/main" "$out/vendor"
work=$(mktemp -d); trap 'gpgconf --homedir "$work/gpg" --kill all 2>/dev/null || true; rm -rf "$work"' EXIT
export GNUPGHOME="$work/gpg"; mkdir -m 700 "$GNUPGHOME"
gpg --batch --quiet --pinentry-mode loopback --passphrase '' \
    --quick-generate-key 'Discovery Bay Practice <practice@dbay.lab>' rsa3072 sign never
gpg --armor --export > "$out/RPM-GPG-KEY-dbay"

# build REPO NAME VERSION RELEASE [extra spec lines] [health status shipped]
build() {
  local repo=$1 name=$2 version=$3 release=$4 extra=${5:-} status=${6:-}
  local install='' files=''
  if [[ -n $status ]]; then
    install="mkdir -p %{buildroot}/etc/harbour; echo status=$status > %{buildroot}/etc/harbour/health.conf"
    files=/etc/harbour/health.conf
  fi
  cat > "$work/$name.spec" <<SPEC
Name: $name
Version: $version
Release: $release
Summary: Practice package for the patching lab
License: MIT
BuildArch: noarch
$extra
%description
Practice package for the patching lab.
%install
mkdir -p %{buildroot}/usr/share/harbour
echo $version-$release > %{buildroot}/usr/share/harbour/$name
$install
%files
/usr/share/harbour/$name
$files
SPEC
  rpmbuild --quiet -bb --define "_topdir $work/rpm" --define '_binary_payload w9.gzdio' \
    --define '_source_filedigest_algorithm 8' --define '_binary_filedigest_algorithm 8' \
    --define '__os_install_post %{nil}' "$work/$name.spec"
  mv "$work/rpm/RPMS/noarch/$name-$version-$release.noarch.rpm" "$out/$repo/"
}

build main harbour-tls 1.0 1
build main harbour-tls 1.0 2
build main harbour-tls 1.0 3
build main harbour-agent 2.0 1 'Requires: harbour-tls = 1.0-1'
build vendor harbour-agent 2.1 1 'Requires: harbour-tls >= 1.0-1'
build main harbour-config 1.0 1 '' ok
build main harbour-config 1.1 1 '' broken

find "$out" -name '*.rpm' -print0 | xargs -0 rpmsign --define '_gpg_name Discovery Bay Practice' \
  --define '_gpg_digest_algo sha256' --addsign > /dev/null
createrepo_c --quiet --general-compress-type=gz "$out/main"
createrepo_c --quiet --general-compress-type=gz "$out/vendor"
modifyrepo_c --mdtype=updateinfo --compress-type=gz "$(dirname "$0")/updateinfo.xml" "$out/main/repodata" > /dev/null
echo "Practice repository ready: $(find "$out" -name '*.rpm' | wc -l) signed packages"
