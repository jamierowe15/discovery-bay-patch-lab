# SPDX-License-Identifier: MIT
"""Compare RPM versions the way rpm does (epoch, version, release)."""
import re
from functools import total_ordering

_SEGMENT = re.compile(r"(\d+|[a-zA-Z]+|~|\^)")


def _compare_part(a, b):
    """rpmvercmp: numbers beat letters, ~ sorts before everything, ^ after the bare version."""
    if a == b:
        return 0
    left, right = _SEGMENT.findall(a), _SEGMENT.findall(b)
    for x, y in zip(left, right):
        if x == y:
            continue
        for mark, result in (("~", -1), ("^", -1)):
            if x == mark:
                return result
            if y == mark:
                return -result
        if x.isdigit() and y.isdigit():
            if int(x) != int(y):
                return 1 if int(x) > int(y) else -1
            continue
        if x.isdigit() != y.isdigit():
            return 1 if x.isdigit() else -1
        return 1 if x > y else -1
    if len(left) == len(right):
        return 0
    longer, sign = (left, 1) if len(left) > len(right) else (right, -1)
    return -sign if longer[min(len(left), len(right))] == "~" else sign


@total_ordering
class EVR:
    __slots__ = ("epoch", "version", "release")

    def __init__(self, epoch, version, release):
        self.epoch = int(epoch or 0)
        self.version = version
        self.release = release

    def _cmp(self, other):
        if self.epoch != other.epoch:
            return 1 if self.epoch > other.epoch else -1
        return _compare_part(self.version, other.version) or _compare_part(self.release, other.release)

    def __eq__(self, other):
        return self._cmp(other) == 0

    def __lt__(self, other):
        return self._cmp(other) < 0

    def __hash__(self):
        return hash((self.epoch, self.version, self.release))

    def __str__(self):
        prefix = f"{self.epoch}:" if self.epoch else ""
        return f"{prefix}{self.version}-{self.release}"
