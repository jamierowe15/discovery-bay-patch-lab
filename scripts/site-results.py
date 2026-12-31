#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jamie Rowe
# SPDX-License-Identifier: MIT
"""Turns the findings of the last run into the few numbers shown on the website."""
import csv
import json
import sys
from pathlib import Path

reports, target = Path(sys.argv[1]), Path(sys.argv[2])
WAITING = ("outstanding", "superseded")


def urgent_row(row):
    """Results from before the Urgent column existed are still readable."""
    if "Urgent" in row:
        return bool(row["Urgent"])
    return row["Type"] == "security" and row["Status"] in WAITING and row["Severity"] in ("Critical", "Important")


def waiting(name):
    with (reports / name).open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    security = [r for r in rows if r["Type"] == "security" and r["Status"] in WAITING]
    return security, {r["Server"] for r in rows}, {r["Server"] for r in rows if urgent_row(r)}


before, servers, _ = waiting("findings-before.csv")
after, later, urgent = waiting("findings-after.csv")
servers |= later
cves = {c for r in before for c in r["CVEs"].split()} - {c for r in after for c in r["CVEs"].split()}
target.write_text(json.dumps({"before": len(before), "after": len(after), "cves": len(cves), "servers": len(servers),
                              "compliant": len(servers - urgent)}) + "\n", encoding="utf-8")
