// SPDX-License-Identifier: MIT
// Version ordering as rpm does it: numbers beat letters, ~ sorts first, ^ sorts after the bare version.
function comparePart(a, b) {
  if (a === b) return 0;
  const split = (text) => text.match(/\d+|[a-zA-Z]+|~|\^/g) || [];
  const left = split(a), right = split(b);
  for (let i = 0; i < Math.min(left.length, right.length); i++) {
    const x = left[i], y = right[i];
    if (x === y) continue;
    for (const mark of ['~', '^']) {
      if (x === mark) return -1;
      if (y === mark) return 1;
    }
    const xNumber = /^\d/.test(x), yNumber = /^\d/.test(y);
    if (xNumber && yNumber) {
      if (Number(x) !== Number(y)) return Number(x) > Number(y) ? 1 : -1;
      continue;
    }
    if (xNumber !== yNumber) return xNumber ? 1 : -1;
    return x > y ? 1 : -1;
  }
  if (left.length === right.length) return 0;
  const longer = left.length > right.length ? left : right, sign = longer === left ? 1 : -1;
  return longer[Math.min(left.length, right.length)] === '~' ? -sign : sign;
}

function compareBuild(a, b) {
  return a.epoch - b.epoch || comparePart(a.version, b.version) || comparePart(a.release, b.release);
}

if (typeof module !== 'undefined') module.exports = { comparePart, compareBuild };
