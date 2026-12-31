# SPDX-FileCopyrightText: 2026 Jamie Rowe
# SPDX-License-Identifier: MIT
"""One small patching cycle through the command line: scan, change, tickets, reports and checklist."""
import json
import subprocess
import sys

import pytest

from patchlab import __main__ as cli
from patchlab import change, checks, report, risk, tickets

UPDATE = """<updates><update type="security"><id>{id}</id><severity>{severity}</severity><title>{id} glibc</title>
<issued date="2025-01-0{day} 00:00:00"/><references><reference type="cve" id="{cve}"/></references><pkglist><collection>
<package name="glibc" arch="x86_64" epoch="0" version="2.34" release="{release}.el9"/></collection></pkglist></update></updates>"""


def lab(evidence, *arguments):
    sys.argv = ["patchlab", "--evidence", str(evidence), *arguments]
    cli.main()


@pytest.fixture
def evidence(tmp_path, monkeypatch):
    for name in ("GH_TOKEN", "SNOW_INSTANCE", "SNOW_USER", "SNOW_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(tickets, "red_hat_says", lambda cve, major="": {"score": "7.8", "fixes": {"RHSA-2023:5453": ""}})
    monkeypatch.setattr(risk, "exceptions", lambda: [])
    for stage, release in (("before", 60), ("after", 90)):
        host = tmp_path / stage / "dbay-dev-el9"
        (host / "updateinfo").mkdir(parents=True)
        (host / "rpmqa.tsv").write_text(f"glibc\t(none)\t2.34\t{release}.el9\tx86_64\t(none)\n")
        (host / "available.txt").write_text("glibc|0|2.34|90.el9|x86_64\n")
        (host / "health.json").write_text(json.dumps({"os": "AlmaLinux 9.8", "app_status": 200}))
        for i, (name, severity, cve, fixed) in enumerate([("ALSA-2025:0001", "Important", "CVE-2023-4911", 80),
                                                          ("ALSA-2025:0002", "Moderate", "CVE-2024-1", 90)], 1):
            (host / "updateinfo" / f"{i}-updateinfo.xml").write_text(
                UPDATE.format(id=name, severity=severity, cve=cve, release=fixed, day=i))
        waiting = "ALSA-2025:0001 Important/Sec. glibc\nALSA-2025:0002 Moderate/Sec. glibc\n" if stage == "before" else ""
        (host / "dnf-updateinfo.txt").write_text(waiting)
    (tmp_path / "kev.json").write_text(json.dumps({"version": "2026.12.29", "cves": ["CVE-2023-4911"]}))
    return tmp_path


def full_cycle(evidence):
    record = str(evidence / "change.json")
    lab(evidence, "assess", "before")
    lab(evidence, "crosscheck", "before")
    lab(evidence, "change-open", record)
    for state in change.FLOW[1:]:
        lab(evidence, "change-move", record, state, f"Moved to {state}")
    lab(evidence, "change-check", record)
    lab(evidence, "assess", "after")
    lab(evidence, "crosscheck", "after")
    lab(evidence, "report")


def test_the_whole_cycle(evidence):
    full_cycle(evidence)
    results = checks.read(evidence)
    assert {name for name, r in results.items() if not r["passed"]} == set()
    assert results["core.known_exploited"]["detail"].startswith("1 CVEs known to be exploited were waiting, 0 are left")
    assert "CVE-2023-4911" in (evidence / "tickets" / "VULN-0001.md").read_text()
    page = (evidence / "reports" / "dashboard.html").read_text()
    assert "1 of 1" in page and "{d[" not in page
    target = evidence / "results.json"
    subprocess.run([sys.executable, str(risk.ROOT / "scripts/site-results.py"), str(evidence / "reports"), str(target)], check=True)
    assert json.loads(target.read_text()) == {"before": 2, "after": 0, "cves": 2, "servers": 1, "compliant": 1}


def test_nothing_is_called_fixed_when_nothing_was_patched(evidence):
    host = "dbay-dev-el9/rpmqa.tsv"
    (evidence / "after" / host).write_text((evidence / "before" / host).read_text())
    full_cycle(evidence)
    failed = {name for name, r in checks.read(evidence).items() if not r["passed"]}
    assert {"core.compliance", "core.known_exploited", "core.tickets"} <= failed
    assert "Not compliant" in (evidence / "reports" / "summary.md").read_text()


def test_a_missing_catalog_fails_its_check(evidence):
    (evidence / "kev.json").unlink()
    full_cycle(evidence)
    assert not checks.read(evidence)["core.known_exploited"]["passed"]


def test_text_from_an_advisory_cannot_change_the_dashboard(evidence):
    full_cycle(evidence)
    record = change.load(evidence / "change.json")
    record["log"].append({"time": "now", "state": "Closed", "note": "<script>alert(1)</script>"})
    found = cli.scan(evidence, "before")
    page = report._dashboard(report.facts(found, found, record, []), {})
    assert "<script>alert(1)" not in page


def test_a_change_cannot_skip_a_state(evidence):
    path = evidence / "change.json"
    change.open_change(path, "Test", ["a"], {"waiting": 1, "critical": 1, "important": 0})
    with pytest.raises(SystemExit, match="Next state: Assess"):
        change.advance(path, "Implement", "In a hurry")


def test_a_change_without_a_backout_plan_is_not_authorized(evidence):
    path = evidence / "change.json"
    record = change.open_change(path, "Test", ["a"], {"waiting": 1, "critical": 1, "important": 0})
    change.advance(path, "Assess", "ok")
    record = change.load(path)
    record["backout_plan"] = ""
    change.save(path, record)
    with pytest.raises(SystemExit, match="backout_plan"):
        change.advance(path, "Authorize", "ok")


def test_a_run_that_stops_early_closes_its_change(evidence):
    path = evidence / "change.json"
    change.open_change(path, "Test", ["a"], {"waiting": 1, "critical": 1, "important": 0})
    change.abandon(path)
    assert change.load(path)["state"] == "Closed"
    assert change.load(path)["log"][-1]["note"].startswith("Not successful")


def test_a_check_that_never_ran_is_a_problem(tmp_path):
    checks.record(tmp_path, "kernel.patched", True, "done")
    text, problems = checks.checklist(tmp_path, ["kernel"])
    assert problems == 2 and "Did not run" in text
