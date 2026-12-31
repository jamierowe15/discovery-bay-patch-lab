# SPDX-FileCopyrightText: 2026 Jamie Rowe
# SPDX-License-Identifier: MIT
"""Decide, for each server and advisory: outstanding, superseded, remediated or unavailable.

Unavailable means the advisory applies, but no enabled repository offers the fixed build. Patching cannot
close it, so it needs a repository change or an accepted exception. It is reported on its own."""
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import risk

SEVERITY_ORDER = {"Critical": 0, "Important": 1, "Moderate": 2, "Low": 3, "None": 4}
# Days allowed to patch, counted from the day the vendor issued the advisory.
SLA_DAYS = {"Critical": 15, "Important": 30, "Moderate": 90, "Low": 180}
EXPLOITED_DAYS = 7  # when attackers already use the flaw, whatever its severity


@dataclass
class Finding:
    host: str
    advisory: object
    status: str
    packages: list = field(default_factory=list)  # (installed Package, fixed Package)
    superseded_by: str = ""
    exploited: list = field(default_factory=list)  # CVEs attackers are known to use
    accepted: str = ""  # who accepted the risk, when someone did

    @property
    def age(self):
        return max(0, (datetime.now(timezone.utc) - self.advisory.issued).days)

    @property
    def overdue(self):
        limit = EXPLOITED_DAYS if self.exploited else SLA_DAYS.get(self.advisory.severity)
        return self.status in ("outstanding", "superseded") and limit is not None and self.age > limit

    @property
    def urgent(self):
        """Keeps the server from being compliant. That a fix is not available yet does not make a server safe."""
        return (self.advisory.kind == "security" and self.status != "remediated" and not self.accepted
                and (bool(self.exploited) or self.advisory.severity in ("Critical", "Important")))


def _same_product(installed, fixed):
    """A module stream only fixes that stream: nodejs:20 says nothing about nodejs:22."""
    return installed.stream == fixed.stream


def assess(host, installed, advisories, offered=None, exploited=frozenset(), exceptions=()):
    matched = {}
    newest = {}
    for advisory in advisories.values():
        pairs = []
        for fixed in advisory.packages:
            current = installed.get((fixed.name, fixed.arch))
            if current and _same_product(current, fixed):
                pairs.append((current, fixed))
        if not pairs:
            continue
        matched[advisory.id] = pairs
        for current, fixed in pairs:
            if current.evr < fixed.evr:
                key = (fixed.name, fixed.arch)
                if key not in newest or newest[key][0].evr < fixed.evr:
                    newest[key] = (fixed, advisory.id)

    findings = []
    for advisory_id, pairs in matched.items():
        advisory = advisories[advisory_id]
        missing = [(c, f) for c, f in pairs if c.evr < f.evr]
        if not missing:
            findings.append(Finding(host, advisory, "remediated", pairs))
            continue
        if offered is not None and not any(
                (f.name, f.arch) in offered and offered[(f.name, f.arch)] >= f.evr for _, f in missing):
            findings.append(Finding(host, advisory, "unavailable", missing))
            continue
        # Superseded: every package it would update has a newer build in another waiting advisory,
        # so installing the newer one delivers this fix too.
        later = [newest[(f.name, f.arch)] for _, f in missing]
        if all(new.evr > f.evr for (_, f), (new, _) in zip(missing, later)):
            findings.append(Finding(host, advisory, "superseded", missing, later[0][1]))
        else:
            findings.append(Finding(host, advisory, "outstanding", missing))
    for finding in findings:
        finding.exploited = sorted(exploited.intersection(finding.advisory.cves))
        entry = risk.accepted(exceptions, host, finding.advisory.id) if finding.status != "remediated" else None
        finding.accepted = entry["owner"] if entry else ""
    findings.sort(key=lambda f: (not f.exploited, SEVERITY_ORDER[f.advisory.severity], f.advisory.issued, f.advisory.id))
    return findings


def is_security(finding):
    return finding.advisory.kind == "security"


def host_summary(findings):
    security = [f for f in findings if is_security(f)]
    waiting = [f for f in security if f.status in ("outstanding", "superseded")]
    return {
        "outstanding": sum(f.status == "outstanding" for f in security),
        "superseded": sum(f.status == "superseded" for f in security),
        "remediated": sum(f.status == "remediated" for f in security),
        "unavailable": sum(f.status == "unavailable" for f in security),
        "critical": sum(f.advisory.severity == "Critical" for f in waiting),
        "important": sum(f.advisory.severity == "Important" for f in waiting),
        "moderate": sum(f.advisory.severity == "Moderate" for f in waiting),
        "low": sum(f.advisory.severity in ("Low", "None") for f in waiting),
        "overdue": sum(f.overdue for f in waiting),
        "cves": len({c for f in waiting for c in f.advisory.cves}),
        "exploited": len({c for f in waiting for c in f.exploited}),
        "accepted": sum(bool(f.accepted) for f in security),
        "compliant": not any(f.urgent for f in security),
    }
