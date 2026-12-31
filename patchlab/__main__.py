# SPDX-FileCopyrightText: 2026 Jamie Rowe
# SPDX-License-Identifier: MIT
"""Command line: python -m patchlab COMMAND"""
import argparse
import json
import sys
from pathlib import Path

from . import change, checks, engine, report, risk, sources, tickets
from .evr import EVR


def scan(evidence, stage):
    base = Path(evidence) / stage
    exploited, accepted = risk.catalog(Path(evidence) / "kev.json")[1], risk.exceptions()
    found = {}
    for host in sources.hosts_in(base):
        installed = sources.read_installed(base / host / "rpmqa.tsv")
        found[host] = engine.assess(host, installed, sources.read_advisories(base / host / "updateinfo"),
                                   sources.read_available(base / host / "available.txt"), exploited, accepted)
    if not found:
        raise SystemExit(f"No servers found in {base}")
    return found


def cmd_exploited(args):
    """Fetch the list of flaws attackers are known to use. Without it the scan still works, but the check fails."""
    path = Path(args.evidence) / "kev.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if risk.download(path):
        version, cves = risk.catalog(path)
        print(f"CISA catalog {version}: {len(cves)} vulnerabilities known to be exploited")


def cmd_assess(args):
    found = scan(args.evidence, args.stage)
    print(f"{'server':24}{'outstanding':>12}{'superseded':>12}{'remediated':>12}{'overdue':>9}{'exploited':>11}{'no fix':>8}  compliant")
    for host, findings in found.items():
        s = engine.host_summary(findings)
        print(f"{host:24}{s['outstanding']:>12}{s['superseded']:>12}{s['remediated']:>12}{s['overdue']:>9}{s['exploited']:>11}"
              f"{s['unavailable']:>8}  "
              f"{'yes' if s['compliant'] else 'NO'}")
    (Path(args.evidence) / args.stage / "findings.csv").write_text(report.to_csv(found), encoding="utf-8")


def cmd_crosscheck(args):
    """The analysis must agree with dnf. A difference is a bug here or a surprise worth reading about."""
    found = scan(args.evidence, args.stage)
    agree = total = 0
    differences = []
    for host, findings in found.items():
        ours = {f.advisory.id for f in findings if f.status != "remediated"}
        dnf = set(sources.read_dnf_list(Path(args.evidence) / args.stage / host / "dnf-updateinfo.txt"))
        agree += len(ours & dnf)
        total += len(ours | dnf)
        differences += [f"{host}: only dnf lists {i}" for i in sorted(dnf - ours)]
        differences += [f"{host}: only this analysis lists {i}" for i in sorted(ours - dnf)]
    (Path(args.evidence) / args.stage / "crosscheck.txt").write_text("\n".join(differences or ["No differences"]) + "\n",
                                                                     encoding="utf-8")
    print("\n".join(differences[:20]))
    checks.record(args.evidence, f"core.crosscheck_{args.stage}", len(differences) <= max(2, total // 10),
                  f"{agree} of {total} waiting advisories match dnf's own list, {len(differences)} differ")


def cmd_change_open(args):
    found = scan(args.evidence, "before")
    totals = [engine.host_summary(f) for f in found.values()]
    counts = {"waiting": sum(t["outstanding"] + t["superseded"] for t in totals),
              "critical": sum(t["critical"] for t in totals), "important": sum(t["important"] for t in totals)}
    record = change.open_change(args.file, "Security patching of the harbour fleet", list(found), counts)
    print(f"{record['number']} opened")


def cmd_change_move(args):
    record = change.advance(args.file, args.state, args.note)
    print(f"{record['number']} is now {record['state']}")


def cmd_change_abandon(args):
    record = change.abandon(args.file)
    print(f"{record['number']} is {record['state']}")


def cmd_change_check(args):
    record = change.load(args.file)
    states = list(dict.fromkeys(entry["state"] for entry in record["log"]))
    where = ", ".join(record["links"].values()) or "local record only"
    checks.record(args.evidence, "core.change_lifecycle", states == change.FLOW, f"{' > '.join(states)} ({where})")


def cmd_pick(args):
    """The most severe outstanding advisory with the fewest packages: a good one to patch by hand."""
    waiting = [f for f in scan(args.evidence, "before")[args.host] if f.status == "outstanding" and engine.is_security(f)]
    if not waiting:
        raise SystemExit("Nothing is outstanding")
    best = min(waiting, key=lambda f: (engine.SEVERITY_ORDER[f.advisory.severity], len(f.packages), f.advisory.id))
    print(best.advisory.id, best.packages[0][1].name, best.packages[0][1].evr, (best.advisory.cves or ["none"])[0])


def cmd_newer(args):
    """Exit 0 when the installed epoch:version-release is at least the wanted one."""
    def parse(text):
        epoch, _, rest = text.rpartition(":")
        version, _, release = rest.rpartition("-")
        return EVR(epoch or 0, version, release)

    sys.exit(0 if parse(args.installed) >= parse(args.wanted) else 1)


def cmd_report(args):
    evidence = Path(args.evidence)
    before, after = scan(evidence, "before"), scan(evidence, "after")
    record = change.load(evidence / "change.json")
    flat = lambda found: [f for findings in found.values() for f in findings]
    index = tickets.write(evidence / "tickets", flat(before), flat(after), record["number"])
    health = {h: json.loads((evidence / "after" / h / "health.json").read_text(encoding="utf-8")) for h in after}
    report.write_all(evidence / "reports", before, after, record, index, health)
    first = {h: engine.host_summary(f) for h, f in before.items()}
    last = {h: engine.host_summary(f) for h, f in after.items()}
    waiting = lambda s: sum(x["outstanding"] + x["superseded"] for x in s.values())
    good = sum(s["compliant"] for s in last.values())
    checks.record(evidence, "core.found_vulnerabilities", waiting(first) > 0,
                  f"{waiting(first)} waiting security advisories found on {len(first)} servers")
    checks.record(evidence, "core.compliance", good == len(last),
                  f"{good} of {len(last)} servers have no urgent advisory left "
                  f"(was {sum(s['compliant'] for s in first.values())})")
    version, _ = risk.catalog(evidence / "kev.json")
    used = lambda found: {c for f in flat(found) if f.status != "remediated" and not f.accepted for c in f.exploited}
    checks.record(evidence, "core.known_exploited", bool(version) and not used(after),
                  f"{len(used(before))} CVEs known to be exploited were waiting, {len(used(after))} are left "
                  f"(CISA catalog {version})" if version else "The CISA catalog could not be downloaded")
    checks.record(evidence, "core.superseded",
                  any(s["superseded"] for s in first.values()) and any(s["remediated"] for s in last.values()),
                  f"{sum(s['superseded'] for s in first.values())} advisories identified as superseded, "
                  f"{sum(s['remediated'] for s in last.values())} as remediated")
    checks.record(evidence, "core.tickets", bool(index) and all(i["state"] == "Resolved" for i in index),
                  f"{sum(i['state'] == 'Resolved' for i in index)} of {len(index)} tickets resolved")
    files = ["dashboard.html", "compliance.xlsx", "patching-review.pptx", "summary.md"]
    checks.record(evidence, "core.reports", all((evidence / "reports" / f).stat().st_size > 0 for f in files),
                  "Dashboard, workbook, presentation and summary written")


def cmd_check(args):
    checks.record(args.evidence, args.name, args.result == "pass", args.detail)


def cmd_checklist(args):
    text, problems = checks.checklist(args.evidence, args.track.split(","))
    Path(args.evidence, "CHECKLIST-RESULTS.md").write_text(text, encoding="utf-8")
    print(text)
    sys.exit(1 if problems else 0)


def main():
    parser = argparse.ArgumentParser(prog="patchlab")
    parser.add_argument("--evidence", default="evidence")
    sub = parser.add_subparsers(required=True)

    def add(name, function, *arguments):
        p = sub.add_parser(name)
        p.set_defaults(run=function)
        for argument in arguments:
            p.add_argument(argument)

    add("exploited", cmd_exploited)
    add("assess", cmd_assess, "stage")
    add("crosscheck", cmd_crosscheck, "stage")
    add("change-open", cmd_change_open, "file")
    add("change-move", cmd_change_move, "file", "state", "note")
    add("change-abandon", cmd_change_abandon, "file")
    add("change-check", cmd_change_check, "file")
    add("pick", cmd_pick, "host")
    add("newer", cmd_newer, "installed", "wanted")
    add("report", cmd_report)
    add("check", cmd_check, "name", "result", "detail")
    add("checklist", cmd_checklist, "track")
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
