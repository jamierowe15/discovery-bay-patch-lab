# SPDX-FileCopyrightText: 2026 Jamie Rowe
# SPDX-License-Identifier: MIT
"""Two things a severity does not tell you: is the flaw being used by attackers, and has someone accepted the risk?"""
import json
import time
import urllib.error
import urllib.request
from datetime import date
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# CISA's catalog of vulnerabilities known to be exploited, from its own GitHub repository and its website.
CATALOG = ["https://raw.githubusercontent.com/cisagov/kev-data/develop/known_exploited_vulnerabilities.json",
           "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"]
NEEDED = ("advisory", "servers", "reason", "owner", "approved", "expires")


def download(path, tries=3):
    """Keep only what is needed. Returns False when neither address answers."""
    for attempt in range(tries):
        for address in CATALOG:
            try:
                with urllib.request.urlopen(address, timeout=60) as reply:
                    data = json.load(reply)
                small = {"version": data["catalogVersion"], "cves": sorted(v["cveID"] for v in data["vulnerabilities"])}
            except (urllib.error.URLError, ValueError, KeyError, OSError) as error:
                print(f"{address}: {error}")
                continue
            Path(path).write_text(json.dumps(small) + "\n", encoding="utf-8")
            return True
        time.sleep(5 * attempt)
    return False


def catalog(path):
    """(version, set of CVEs). The version is empty when the catalog was never downloaded."""
    if not Path(path).exists():
        return "", frozenset()
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data["version"], frozenset(data["cves"])


def exceptions(path=ROOT / "exceptions.json"):
    """Accepted risks. An entry without an owner, a reason or an end date is a mistake, so it stops the run."""
    entries = json.loads(Path(path).read_text(encoding="utf-8"))
    for entry in entries:
        missing = [name for name in NEEDED if not entry.get(name)]
        if missing:
            raise SystemExit(f"exceptions.json: {entry.get('advisory', 'an entry')} has no {', '.join(missing)}")
        date.fromisoformat(entry["approved"])
        date.fromisoformat(entry["expires"])
    return entries


def accepted(entries, host, advisory_id, today=None):
    """The entry that covers this server and advisory today, or None. An expired entry covers nothing."""
    today = today or date.today()
    for entry in entries:
        if (entry["advisory"] == advisory_id and any(fnmatch(host, pattern) for pattern in entry["servers"])
                and date.fromisoformat(entry["approved"]) <= today <= date.fromisoformat(entry["expires"])):
            return entry
    return None
