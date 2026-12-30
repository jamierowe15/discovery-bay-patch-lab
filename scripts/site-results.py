#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Turns the findings of the last run into the few numbers shown on the website."""
import csv
import json
import sys
from pathlib import Path

reports, target = Path(sys.argv[1]), Path(sys.argv[2])
WAITING = ("outstanding", "superseded")


def waiting(name):
    with (reports / name).open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    security = [r for r in rows if r["Type"] == "security" and r["Status"] in WAITING]
    return security, {r["Server"] for r in rows}


before, servers = waiting("findings-before.csv")
after, later = waiting("findings-after.csv")
servers |= later
urgent = {r["Server"] for r in after if r["Severity"] in ("Critical", "Important")}
cves = {c for r in before for c in r["CVEs"].split()} - {c for r in after for c in r["CVEs"].split()}
target.write_text(json.dumps({"before": len(before), "after": len(after), "cves": len(cves), "servers": len(servers),
                              "compliant": len(servers - urgent)}) + "\n", encoding="utf-8")
