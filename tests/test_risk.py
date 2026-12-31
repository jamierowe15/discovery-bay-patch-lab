# SPDX-FileCopyrightText: 2026 Jamie Rowe
# SPDX-License-Identifier: MIT
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from patchlab import risk
from patchlab.engine import assess, host_summary
from patchlab.evr import EVR
from patchlab.sources import Advisory, Package


def build(version):
    return Package("glibc", "x86_64", EVR(0, version, "1.el9"))


def advisory(name="A", severity="Moderate", age=30):
    return Advisory(name, "security", severity, name, datetime.now(timezone.utc) - timedelta(days=age),
                    cves=["CVE-2023-4911"], packages=[build("2")])


def one(item, installed="1", **options):
    package = build(installed)
    return assess("dbay-prod-web-el9", {(package.name, package.arch): package}, {item.id: item}, **options)


def entry(**changes):
    today = date.today()
    return {"advisory": "A", "servers": ["dbay-prod-*"], "reason": "No fix yet", "owner": "Nadia Brown",
            "approved": str(today - timedelta(days=1)), "expires": str(today + timedelta(days=30)), **changes}


def test_a_known_exploited_flaw_is_urgent_whatever_its_severity():
    quiet, loud = one(advisory()), one(advisory(), exploited={"CVE-2023-4911"})
    assert host_summary(quiet)["compliant"] and not quiet[0].overdue
    assert not host_summary(loud)["compliant"] and loud[0].overdue


def test_known_exploited_comes_before_critical():
    other = Advisory("B", "security", "Critical", "B", datetime.now(timezone.utc), cves=["CVE-1"], packages=[build("2")])
    found = assess("h", {("glibc", "x86_64"): build("1")}, {"B": other, "A": advisory()}, exploited={"CVE-2023-4911"})
    assert [f.advisory.id for f in found] == ["A", "B"]


def test_no_fix_available_does_not_make_a_server_compliant():
    found = one(advisory(severity="Critical"), offered={})
    assert found[0].status == "unavailable"
    assert not host_summary(found)["compliant"]


def test_an_accepted_risk_lets_the_server_pass_until_it_expires():
    item = advisory(severity="Critical")
    summary = host_summary(one(item, offered={}, exceptions=[entry()]))
    assert summary["compliant"] and summary["accepted"] == 1
    late = entry(expires=str(date.today() - timedelta(days=1)), approved="2020-01-01")
    assert not host_summary(one(item, offered={}, exceptions=[late]))["compliant"]


def test_an_accepted_risk_covers_only_its_own_servers():
    assert risk.accepted([entry()], "dbay-prod-web-el9", "A")
    assert risk.accepted([entry()], "dbay-dev-el9", "A") is None
    assert risk.accepted([entry()], "dbay-prod-web-el9", "B") is None


@pytest.mark.parametrize("field", ["owner", "reason", "expires"])
def test_an_accepted_risk_needs_an_owner_a_reason_and_an_end(tmp_path, field):
    (tmp_path / "e.json").write_text(json.dumps([entry(**{field: ""})]))
    with pytest.raises(SystemExit, match=field):
        risk.exceptions(tmp_path / "e.json")


def test_the_file_in_this_repository_is_valid():
    assert isinstance(risk.exceptions(), list)


def test_the_catalog_survives_one_address_being_down(tmp_path, monkeypatch):
    good = tmp_path / "source.json"
    good.write_text(json.dumps({"catalogVersion": "2026.12.29", "vulnerabilities": [{"cveID": "CVE-2023-4911"}]}))
    monkeypatch.setattr(risk, "CATALOG", [(tmp_path / "missing.json").as_uri(), good.as_uri()])
    assert risk.download(tmp_path / "kev.json")
    assert risk.catalog(tmp_path / "kev.json") == ("2026.12.29", {"CVE-2023-4911"})
    monkeypatch.setattr(risk, "CATALOG", [(tmp_path / "missing.json").as_uri()])
    assert not risk.download(tmp_path / "none.json", tries=1)
    assert risk.catalog(tmp_path / "none.json") == ("", frozenset())
