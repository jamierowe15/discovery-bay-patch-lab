# SPDX-License-Identifier: MIT
"""Read what the servers gave us: installed packages and repository advisories."""
import bz2
import gzip
import lzma
import re
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .evr import EVR

MULTI_INSTALL = ("kernel", "kernel-core", "kernel-modules", "kernel-modules-core",
                 "kernel-modules-extra", "kernel-devel", "gpg-pubkey")


@dataclass(frozen=True)
class Package:
    name: str
    arch: str
    evr: EVR
    stream: str = ""

    def __str__(self):
        return f"{self.name}-{self.evr}.{self.arch}"


@dataclass
class Advisory:
    id: str
    kind: str
    severity: str
    title: str
    issued: datetime
    description: str = ""
    cves: list = field(default_factory=list)
    red_hat: list = field(default_factory=list)  # the Red Hat advisories this one is based on
    packages: list = field(default_factory=list)

    @property
    def url(self):
        if self.id.startswith("RH"):
            return f"https://access.redhat.com/errata/{self.id}"
        if self.id.startswith("AL"):
            major = self.packages[0].evr.release.split(".el")[-1][:2].strip("_.") if self.packages else "9"
            return f"https://errata.almalinux.org/{major}/{self.id.replace(':', '-')}.html"
        return ""


def read_installed(path):
    """Return {(name, arch): Package}, newest build only when several are installed (kernels)."""
    installed = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        name, epoch, version, release, arch, label = (line.split("\t") + ["", ""])[:6]
        if name == "gpg-pubkey":
            continue
        stream = ":".join(label.split(":")[:2]) if label and label != "(none)" else ""
        package = Package(name, arch, EVR(0 if epoch == "(none)" else epoch, version, release), stream)
        known = installed.get((name, arch))
        if known is None or known.evr < package.evr:
            installed[(name, arch)] = package
    return installed


def read_available(path):
    """Newest build per (name, arch) that the enabled repositories offer. None when it was not collected."""
    if not Path(path).exists():
        return None
    offered = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        words = line.strip().split("|")
        if len(words) == 5:
            evr = EVR(words[1], words[2], words[3])
            key = (words[0], words[4])
            if key not in offered or offered[key] < evr:
                offered[key] = evr
    return offered


def _open(path):
    data = Path(path).read_bytes()
    if data[:2] == b"\x1f\x8b":
        return gzip.decompress(data)
    if data[:6] == b"\xfd7zXZ\x00":
        return lzma.decompress(data)
    if data[:3] == b"BZh":
        return bz2.decompress(data)
    if data[:4] == b"\x28\xb5\x2f\xfd":
        return subprocess.run(["zstd", "-dc"], input=data, stdout=subprocess.PIPE, check=True).stdout
    return data


def _date(text):
    text = (text or "").strip()
    if text.isdigit():
        return datetime.fromtimestamp(int(text), tz=timezone.utc)
    for length, pattern in ((19, "%Y-%m-%d %H:%M:%S"), (10, "%Y-%m-%d")):
        try:
            return datetime.strptime(text[:length].replace("T", " "), pattern).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return datetime(1970, 1, 1, tzinfo=timezone.utc)


def read_advisories(folder):
    """Merge every updateinfo file in a folder. The same advisory can appear in two repositories."""
    advisories = {}
    for path in sorted(Path(folder).glob("*updateinfo*")):
        for node in ET.fromstring(_open(path)).iter("update"):
            advisory_id = (node.findtext("id") or "").strip()
            if not advisory_id:
                continue
            issued = node.find("issued")
            advisory = advisories.get(advisory_id)
            if advisory is None:
                severity = (node.findtext("severity") or "").strip().title()
                advisory = advisories[advisory_id] = Advisory(
                    id=advisory_id, kind=node.get("type", ""),
                    severity=severity if severity in ("Critical", "Important", "Moderate", "Low") else "None",
                    title=(node.findtext("title") or "").strip(),
                    issued=_date(issued.get("date") if issued is not None else ""),
                    description=(node.findtext("description") or "").strip())
            for ref in node.iter("reference"):
                cve = ref.get("id") or ""
                if ref.get("type") == "cve" and cve and cve not in advisory.cves:
                    advisory.cves.append(cve)
                if re.fullmatch(r"RH[SBE]A-\d{4}:\d+", cve) and cve != advisory_id and cve not in advisory.red_hat:
                    advisory.red_hat.append(cve)
            for collection in node.iter("collection"):
                module = collection.find("module")
                stream = f"{module.get('name')}:{module.get('stream')}" if module is not None else ""
                for item in collection.iter("package"):
                    if item.get("arch") == "src":
                        continue
                    package = Package(item.get("name"), item.get("arch"),
                                      EVR(item.get("epoch"), item.get("version"), item.get("release")), stream)
                    if package not in advisory.packages:
                        advisory.packages.append(package)
    return advisories


def hosts_in(stage_dir):
    return sorted(p.name for p in Path(stage_dir).iterdir() if (p / "rpmqa.tsv").exists())


def read_dnf_list(path):
    """Advisory ids from `dnf updateinfo list` output."""
    ids = defaultdict(set)
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        words = line.split()
        if len(words) >= 3 and ":" in words[0] and "-" in words[0]:
            ids[words[0]].add(words[-1])
    return ids
