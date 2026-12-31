#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jamie Rowe
# SPDX-License-Identifier: MIT
"""Draws the status cards on the front page: a buoy for each workflow, lit by its latest result.

usage: status-cards.py FOLDER        needs the gh command and GITHUB_REPOSITORY
       status-cards.py --license FILE   draws the licence card, which never changes
"""
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

CARDS = (  # workflow, title, buoy colour
    ("lab", "Patching lab", "#f0876c"),
    ("satellite", "Satellite", "#f3c566"),
    ("aap", "Automation Platform", "#ab9bee"),
)
LAMP = {"success": "#8ff0bd", "failure": "#ff9c86"}
BOB = ('<animateTransform attributeName="transform" type="rotate" values="-6 40 66;6 40 66;-6 40 66" '
       'dur="{}s" calcMode="spline" keySplines=".4 0 .6 1;.4 0 .6 1" repeatCount="indefinite"/>')


def latest(name):
    """The newest finished run on main: its result, and the day it ran in Toronto."""
    path = f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/{name}.yml/runs"
    out = subprocess.run(["gh", "api", f"{path}?branch=main&status=completed&per_page=10"],
                         capture_output=True, text=True, check=True).stdout
    for run in json.loads(out)["workflow_runs"]:
        if run["conclusion"] not in ("cancelled", "skipped"):
            day = dt.datetime.fromisoformat(run["run_started_at"].replace("Z", "+00:00"))
            return run["conclusion"], day.astimezone(ZoneInfo("America/Toronto"))
    return "none", None


def wave(y, height, opacity, seconds):
    return (f'<path d="M-80 {y}q20-{height} 40 0{"t40 0" * 10}V90H-80Z" fill="#7fd0d6" opacity="{opacity}">'
            f'<animateTransform attributeName="transform" type="translate" values="0 0;80 0" dur="{seconds}s" '
            'repeatCount="indefinite"/></path>')


def card(title, line, colour, picture):
    font = 'font-family="Segoe UI,Helvetica,Arial,sans-serif"'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 264 84" width="264" height="84" role="img" '
        f'aria-label="{title}: {line}"><!-- SPDX-License-Identifier: MIT --><defs>'
        '<linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#1d3f57"/>'
        '<stop offset="1" stop-color="#2f7482"/></linearGradient>'
        '<clipPath id="c"><rect width="264" height="84" rx="26"/></clipPath></defs>'
        f'<g clip-path="url(#c)"><rect width="264" height="84" fill="url(#g)"/>{wave(68, 9, .22, 9)}{picture}'
        f'{wave(74, 8, .38, 6)}</g>'
        f'<text x="80" y="35" {font} font-size="17" font-weight="600" fill="#ffffff">{title}</text>'
        f'<text x="80" y="56" {font} font-size="14.5" fill="{colour}">{line}</text></svg>\n'
    )


def buoy(paint, lamp, seconds):
    return (
        f'<g>{BOB.format(seconds)}<circle cx="40" cy="20" r="15" fill="{lamp}" opacity=".22">'
        '<animate attributeName="opacity" values=".1;.42;.1" dur="2.6s" repeatCount="indefinite"/></circle>'
        f'<circle cx="40" cy="20" r="6" fill="{lamp}"/><path d="M35 27h10l3 14H32z" fill="#fff" opacity=".9"/>'
        f'<path d="M29 41h22l6 26a4 4 0 0 1-4 5H27a4 4 0 0 1-4-5z" fill="{paint}"/>'
        '<path d="M27.200 49h25.600l1.700 8H25.500z" fill="#fff" opacity=".85"/></g>'
    )


LIGHTHOUSE = (
    '<path d="M46 21L74 11v20z" fill="#ffe7a8" opacity=".35"><animate attributeName="opacity" '
    'values=".12;.5;.12" dur="4s" repeatCount="indefinite"/></path>'
    '<path d="M33 14l7-7 7 7z" fill="#f0876c"/><rect x="34.500" y="15" width="11" height="12" rx="2" fill="#ffe7a8"/>'
    '<rect x="31" y="27" width="18" height="4" rx="2" fill="#fff"/><path d="M34 31h12l5 44H29z" fill="#fff"/>'
    '<path d="M33 40h14l1.100 9H32zM30.900 58h18.200l1.100 9H29.900z" fill="#f0876c"/>'
)


def main():
    if sys.argv[1] == "--license":
        Path(sys.argv[2]).write_text(card("MIT license", "Free to use", "#ffe7a8", LIGHTHOUSE), encoding="utf-8")
        return
    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=True)
    for number, (name, title, paint) in enumerate(CARDS):
        result, day = latest(name)
        lamp = LAMP.get(result, LAMP["failure"] if day else "#c9d6dc")
        word = "Passed" if result == "success" else "Failed"
        line = f"{word} {day.day} {day:%b %Y}" if day else "Not run yet"
        (target / f"{name}.svg").write_text(card(title, line, lamp, buoy(paint, lamp, 4 + number * .7)), encoding="utf-8")
        print(f"{title}: {line}")


if __name__ == "__main__":
    main()
