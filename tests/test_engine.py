# SPDX-License-Identifier: MIT
from datetime import datetime, timezone

import pytest

from patchlab.engine import assess, host_summary
from patchlab.evr import EVR
from patchlab.sources import Advisory, Package, read_advisories, read_installed


@pytest.mark.parametrize("older,newer", [
    ((0, "1.0", "1.el9"), (0, "1.0", "2.el9")),
    ((0, "1.9", "1"), (0, "1.10", "1")),
    ((0, "9.9", "1"), (1, "1.0", "1")),
    ((0, "3.0.7", "24.el9"), (0, "3.0.7", "24.el9_4.1")),
    ((0, "1.0~rc1", "1"), (0, "1.0", "1")),
    ((0, "1.0", "1"), (0, "1.0^git1", "1")),
    ((0, "1.0^git1", "1"), (0, "1.0.1", "1")),
    ((0, "1.0a", "1"), (0, "1.0.1", "1")),
    ((0, "2.0", "1"), (0, "2.0.1", "1")),
])
def test_rpm_ordering(older, newer):
    assert EVR(*older) < EVR(*newer)
    assert EVR(*newer) > EVR(*older)


def test_leading_zeros_are_equal():
    assert EVR(0, "1.05", "1") == EVR(0, "1.5", "1")


def pkg(version, name="openssl-libs", stream=""):
    return Package(name, "x86_64", EVR(0, version, "1.el9"), stream)


def adv(advisory_id, *packages, severity="Important"):
    return Advisory(advisory_id, "security", severity, advisory_id, datetime(2026, 1, 1, tzinfo=timezone.utc),
                    cves=["CVE-" + advisory_id], packages=list(packages))


def run(installed, *advisories):
    found = assess("h", {(p.name, p.arch): p for p in installed}, {a.id: a for a in advisories})
    return {f.advisory.id: f for f in found}


def test_three_states():
    result = run([pkg("2")], adv("OLD", pkg("2")), adv("MID", pkg("3")), adv("NEW", pkg("4")))
    assert result["OLD"].status == "remediated"
    assert result["MID"].status == "superseded" and result["MID"].superseded_by == "NEW"
    assert result["NEW"].status == "outstanding"


def test_not_superseded_when_one_package_has_no_newer_fix():
    result = run([pkg("1"), pkg("1", "openssl")],
                 adv("A", pkg("2"), pkg("2", "openssl")), adv("B", pkg("3")))
    assert result["A"].status == "outstanding"


def test_package_not_installed_is_not_a_finding():
    assert run([pkg("1")], adv("A", pkg("2", "httpd"))) == {}


def test_module_streams_do_not_mix():
    result = run([pkg("18", "nodejs", "nodejs:18")], adv("A", pkg("20", "nodejs", "nodejs:20")))
    assert result == {}


def test_superseded_critical_still_blocks_compliance():
    found = assess("h", {("openssl-libs", "x86_64"): pkg("1")},
                   {a.id: a for a in (adv("A", pkg("2"), severity="Critical"), adv("B", pkg("3"), severity="Low"))})
    assert host_summary(found)["compliant"] is False


def test_newest_kernel_wins(tmp_path):
    f = tmp_path / "rpmqa.tsv"
    f.write_text("kernel-core\t0\t5.14.0\t427.el9\tx86_64\t(none)\t1\n"
                 "kernel-core\t0\t5.14.0\t503.el9\tx86_64\t(none)\t2\n"
                 "gpg-pubkey\t0\tabc\tdef\t(none)\t(none)\t1\n")
    installed = read_installed(f)
    assert len(installed) == 1
    assert str(installed[("kernel-core", "x86_64")].evr) == "5.14.0-503.el9"


def test_updateinfo_parsing(tmp_path):
    (tmp_path / "x-updateinfo.xml").write_text("""<updates><update type="security">
      <id>RHSA-2026:1</id><title>openssl</title><severity>important</severity><issued date="2026-02-03 04:05:06"/>
      <references><reference type="cve" id="CVE-2026-1"/><reference type="bugzilla" id="5"/><reference type="rhsa" id="RHSA-2026:7"/></references>
      <pkglist><collection><module name="m" stream="1"/>
      <package name="a" epoch="1" version="2" release="3" arch="x86_64"/>
      <package name="a" epoch="1" version="2" release="3" arch="src"/></collection></pkglist></update></updates>""")
    a = read_advisories(tmp_path)["RHSA-2026:1"]
    assert (a.severity, a.cves, a.issued.year) == ("Important", ["CVE-2026-1"], 2026)
    assert [str(p) for p in a.packages] == ["a-1:2-3.x86_64"]
    assert a.red_hat == ["RHSA-2026:7"]
    assert a.packages[0].stream == "m:1"
    assert a.url == "https://access.redhat.com/errata/RHSA-2026:1"


def test_no_fixed_build_in_the_repositories():
    installed = {("openssl-libs", "x86_64"): pkg("1")}
    found = assess("h", installed, {"A": adv("A", pkg("3"), severity="Critical")},
                   {("openssl-libs", "x86_64"): EVR(0, "2", "1.el9")})
    assert found[0].status == "unavailable"
    assert host_summary(found)["unavailable"] == 1


def test_offered_build_keeps_the_finding_outstanding():
    installed = {("openssl-libs", "x86_64"): pkg("1")}
    found = assess("h", installed, {"A": adv("A", pkg("3"))}, {("openssl-libs", "x86_64"): EVR(0, "4", "1.el9")})
    assert found[0].status == "outstanding"
