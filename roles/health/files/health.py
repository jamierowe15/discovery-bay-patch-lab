#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Snapshot of server health as JSON. Runs on Python 3.6 (RHEL 8) and later."""
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request


def run(*command):
    try:
        done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True,
                              timeout=300)
        return done.returncode, done.stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as error:
        return 127, str(error)


def units(*flags):
    code, out = run("systemctl", "list-units", "--no-legend", "--plain", "--no-pager", *flags)
    return sorted(line.split()[0] for line in out.splitlines() if line.strip()) if code == 0 else []


def listening():
    ports = set()
    for table in ("/proc/net/tcp", "/proc/net/tcp6"):
        if os.path.exists(table):
            with open(table) as handle:
                for line in handle.readlines()[1:]:
                    fields = line.split()
                    if fields[3] == "0A":
                        ports.add(int(fields[1].rsplit(":", 1)[1], 16))
    return sorted(ports)


def app(url):
    try:
        with urllib.request.urlopen(url, timeout=10) as reply:
            return reply.status
    except urllib.error.HTTPError as error:
        return error.code
    except (OSError, ValueError):
        return 0


def os_release():
    values = {}
    with open("/etc/os-release") as handle:
        for line in handle:
            key, _, value = line.strip().partition("=")
            values[key] = value.strip('"')
    return values


release = os_release()
check_code, check_out = run("dnf", "-q", "-C", "check")
code, packages = run("rpm", "-qa")
print(json.dumps({
    "hostname": os.uname().nodename,
    "os": release.get("PRETTY_NAME"),
    "version": release.get("VERSION_ID"),
    "kernel": os.uname().release,
    "packages": len(packages.splitlines()),
    "services": units("--type=service", "--state=running"),
    "failed_units": units("--state=failed"),
    "ports": listening(),
    "app_status": app(sys.argv[1]) if len(sys.argv) > 1 else None,
    "free_mb": {path: shutil.disk_usage(path).free // 2**20 for path in ("/", "/var", "/boot") if os.path.isdir(path)},
    "dependency_problems": len(check_out.splitlines()) if check_code else 0,
}, sort_keys=True))
