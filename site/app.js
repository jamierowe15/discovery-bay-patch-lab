// SPDX-License-Identifier: MIT
const KB = 'https://github.com/jamierowe15/discovery-bay-patch-lab/blob/main/docs/kb/';
const $ = (id) => document.getElementById(id);
const pick = (list) => list[Math.floor(Math.random() * list.length)];
const shuffle = (list) => {
  const out = [...list];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
};
const make = (tag, text, className) => {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
};

// The barge -------------------------------------------------------------------------------------------------------
const servers = ['dev el8', 'dev el9', 'dev el10', 'app el8', 'web el9', 'db el10'];
$('stack').innerHTML = servers.map((name, i) => {
  const x = 366 + i * 80, [role, system] = name.split(' ');
  return `<rect class="box" x="${x}" y="112" width="70" height="122" rx="16"/><circle class="lamp red" cx="${x + 35}" cy="140" r="10"/>
    <text x="${x + 35}" y="186" text-anchor="middle" fill="#214e60" font-family="monospace" font-size="18">${role}</text>
    <text x="${x + 35}" y="210" text-anchor="middle" fill="#4a7582" font-family="monospace" font-size="16">${system}</text>`;
}).join('');
const lamps = [...document.querySelectorAll('.lamp')];
const lamp = (i, color) => lamps[i].setAttribute('class', `lamp ${color}`);
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const say = (text) => { $('log').append(make('li', text)); $('log').scrollTop = $('log').scrollHeight; };

$('sail').addEventListener('click', async () => {
  $('sail').disabled = true;
  $('log').textContent = '';
  const faulty = $('sabotage').checked ? Math.floor(Math.random() * 6) : -1;
  servers.forEach((_, i) => lamp(i, 'red'));
  say('Change raised, reviewed and approved. Window open.');
  await wait(700);
  let stopped = false;
  for (let i = 0; i < 6 && !stopped; i++) {
    if (i === 3) { say('All dev servers are healthy. Production may start, one server at a time.'); await wait(700); }
    lamp(i, 'amber');
    say(`${servers[i]}: checks passed, installing updates`);
    await wait(750);
    if (i === faulty) {
      lamp(i, 'red');
      say(`${servers[i]}: application answers 503. Stopping here.`);
      await wait(900);
      say(`${servers[i]}: dnf history undo last. Application healthy again, still unpatched.`);
      for (let rest = i + 1; rest < 6; rest++) lamp(rest, 'off');
      say(i < 3 ? 'Production was never touched. That is what dev is for.' : 'The remaining servers were not touched.');
      stopped = true;
    } else {
      lamp(i, 'green');
      say(`${servers[i]}: healthy`);
    }
  }
  if (!stopped) say('Scanned again: no Critical or Important advisory left. Change closed.');
  $('sail').disabled = false;
  $('sail').textContent = 'Run it again';
});

// The ticket desk -------------------------------------------------------------------------------------------------
const tickets = [
  { title: 'A vendor agent blocks the fix', screen: 'Problem: package vendor-agent-2.0-1 requires openssl-libs = 3.0.7-24,\nbut none of the providers can be installed',
    good: 'Look for a newer agent and update both in one transaction', bad: ['Add --allowerasing and move on', 'Install the library with rpm --nodeps'],
    why: 'The agent is pinned to the old library, so they must move together. The first shortcut can remove the agent, the second leaves it broken.', kb: 'KB-03-dependency-conflict.md' },
  { title: 'The scanner says openssl is too old', screen: 'Scanner: fixed upstream in 3.0.8, installed 3.0.7\n$ rpm -q --changelog openssl-libs | grep CVE\n- Fix for the same CVE the scanner reported',
    good: 'Close it as a false positive, with the changelog as proof', bad: ['Compile 3.0.8 from source', 'Remove openssl until a fix ships'],
    why: 'Red Hat puts security fixes into the version it already ships. The release number changes, the upstream version does not.', kb: 'KB-04-scanner-disagrees.md' },
  { title: 'dnf refuses a package', screen: 'Public key for tool-1.4-2.rpm is not installed\nError: GPG check FAILED',
    good: "Get the vendor's key, compare its fingerprint, import it", bad: ['Set gpgcheck=0 for this one run', 'Download the package again until it works'],
    why: 'That check is what stops a tampered package. Switching it off, even once, defeats the point of patching.', kb: 'KB-02-gpg-key.md' },
  { title: 'Production, server one of three', screen: 'web01: updates installed\nweb01: application answers 503\nweb02: waiting\nweb03: waiting',
    good: 'Stop, undo the update on web01, and check it again', bad: ['Finish the other two, then look at web01', 'Reboot all three and hope'],
    why: 'One broken server is an incident. Three is an outage. Patching one at a time only helps if you stop.', kb: 'KB-06-rollback.md' },
  { title: 'Two advisories, one library', screen: 'installed   zlib-1.2.11-40\nadvisory A  fixed in zlib-1.2.11-41\nadvisory B  fixed in zlib-1.2.11-43',
    good: 'Install B. It carries the fix from A as well', bad: ['Install A first, then B in the next window', 'Install A only, because it came first'],
    why: 'A is superseded by B. Both tickets close with one update.', kb: 'KB-08-superseded.md' },
  { title: 'Patched last night, still vulnerable', screen: '$ rpm -q kernel-core | tail -1\nkernel-core-5.14.0-570.el9\n$ uname -r\n5.14.0-427.el9',
    good: 'Schedule a reboot. The new kernel is installed but not running', bad: ['Install the kernel again', 'Remove the old kernel straight away'],
    why: 'A kernel only protects the server once it is running. Keep the old one, because it is your way back.', kb: 'KB-05-kernel-fallback.md' },
  { title: 'Nothing to do?', screen: '$ dnf upgrade\nNothing to do.\nScanner: 1 Critical advisory still open on this server',
    good: 'Check for exclude lines and version locks', bad: ['Close the ticket, dnf says it is done', 'Reinstall every package'],
    why: 'A forgotten exclude hides the update from dnf, but not from the scanner. dnf --disableexcludes=all check-update shows the truth.', kb: 'KB-04-scanner-disagrees.md' },
  { title: 'Lost at sea', screen: '$ subscription-manager refresh\nUnit has been deleted',
    good: 'Run subscription-manager clean, then register again', bad: ['Copy the certificates from another server', 'Add a public repository by hand'],
    why: 'The Satellite has forgotten this server. Copied certificates would give two servers one identity.', kb: 'KB-07-registration.md' },
  { title: 'Someone important is in a hurry', screen: 'Change state: Authorize (not approved yet)\nChat: "It is just a small update, can you do it now?"',
    good: 'Ask for an emergency change, and patch once it is approved', bad: ['Patch now and fill in the change later', 'Patch only half the servers for now'],
    why: 'Urgent work has its own fast route. If it breaks without an approved change, nobody knows what happened or how to go back.', kb: '../SOP-monthly-patching.md' },
];
let queue, position, points;
function begin() { queue = shuffle(tickets); position = points = 0; deal(); }
function deal() {
  const box = $('ticket');
  box.textContent = '';
  if (position === queue.length) {
    box.append(make('h3', `${points} of ${queue.length} right`), make('p',
      points === queue.length ? 'A clean shift. The bay is safe with you.' : points > 5
        ? 'Solid work. The ones you missed all have an article in the knowledge base.' : 'Everyone starts somewhere. Read the articles, then take another shift.'));
    const again = make('button', 'Take another shift', 'next');
    again.addEventListener('click', begin);
    box.append(again);
    return;
  }
  const item = queue[position], count = make('div', '', 'count');
  count.append(make('span', `Ticket ${position + 1} of ${queue.length}`), make('span', `${points} right`));
  const options = make('div', '', 'options');
  box.append(count, make('h3', item.title), make('pre', item.screen), options);
  for (const text of shuffle([item.good, ...item.bad])) {
    const button = make('button', text);
    button.type = 'button';
    button.addEventListener('click', () => {
      const right = text === item.good;
      if (right) points++; else button.classList.add('wrong');
      for (const other of options.children) {
        other.disabled = true;
        if (other.textContent === item.good) other.classList.add('right');
      }
      const why = make('div', '', 'why'), reason = make('p', `${right ? 'Right.' : 'Not this time.'} ${item.why} `);
      const link = make('a', 'Read the article');
      link.href = KB + item.kb;
      reason.append(link);
      const next = make('button', position + 1 === queue.length ? 'See your score' : 'Next ticket', 'next');
      next.addEventListener('click', () => { position++; deal(); });
      why.append(reason, next);
      why.setAttribute('aria-live', 'polite');
      box.append(why);
      next.focus({ preventScroll: true });
    });
    options.append(button);
  }
}
begin();

// Version duel ----------------------------------------------------------------------------------------------------
const number = (max) => Math.floor(Math.random() * max) + 1;
const show = (x) => `${x.epoch ? x.epoch + ':' : ''}${x.version}-${x.release}`;
const traps = [
  () => { const m = number(5), n = number(9); return [[0, `${m}.${n}`, '1.el9'], [0, `${m}.${n + 1 + number(12)}`, '1.el9'], 'Each number is compared as a number, so .10 comes after .9.']; },
  () => { const m = number(9); return [[0, `${m + number(9)}.0`, '1.el9'], [1, `${m}.0`, '1.el9'], 'The epoch, the number before the colon, beats everything after it.']; },
  () => { const m = number(9); return [[0, `${m}.0~rc${number(4)}`, '1.el9'], [0, `${m}.0`, '1.el9'], 'A tilde marks a pre-release, which sorts before the finished version.']; },
  () => { const m = number(9), r = number(40); return [[0, `${m}.0.7`, `${r}.el9`], [0, `${m}.0.7`, `${r}.el9_4.${number(5)}`], 'Same version, longer release: the extra part is a later fix for a minor release.']; },
  () => { const m = number(9), r = number(60); return [[0, `${m}.2.11`, `${r}.el9`], [0, `${m}.2.11`, `${r + number(9)}.el9`], 'The version is the same, so the release decides. That is where backported fixes show.']; },
  () => { const m = number(9); return [[0, `${m}.0a`, '1.el9'], [0, `${m}.0.1`, '1.el9'], 'A number beats a letter, so .0.1 is newer than .0a.']; },
  () => { const m = number(9); return [[0, `${m}.1`, `${10 + number(80)}.el9`], [0, `${m}.2`, '1.el9'], 'The version is compared first. The release only breaks a tie.']; },
  () => { const m = number(9); return [[0, `${m}.4`, '1.el9'], [0, `${m}.4^git${number(900)}`, '1.el9'], 'A caret marks a snapshot taken after the release, so it is newer.']; },
];
let pair, reason, answered, streak = 0, best = 0;
try { best = Number(localStorage.getItem('dbay-best')) || 0; } catch { /* no storage, no record */ }
$('best').textContent = best;
function duel() {
  const [older, newer, text] = pick(traps)();
  const build = ([epoch, version, release]) => ({ epoch, version, release });
  pair = shuffle([build(older), build(newer)]);
  reason = text;
  answered = false;
  ['a', 'b'].forEach((id, i) => { $(id).textContent = show(pair[i]); $(id).className = 'v'; });
}
function choose(index) {
  if (answered) { duel(); $('verdict').textContent = 'Pick the one rpm would install as the update.'; return; }
  answered = true;
  const winner = compareBuild(pair[0], pair[1]) > 0 ? 0 : 1, right = index === winner;
  streak = right ? streak + 1 : 0;
  best = Math.max(best, streak);
  try { localStorage.setItem('dbay-best', best); } catch { /* fine */ }
  $('streak').textContent = streak;
  $('best').textContent = best;
  $(winner ? 'b' : 'a').classList.add('hit');
  if (!right) $(index ? 'b' : 'a').classList.add('miss');
  $('verdict').textContent = `${right ? 'Right.' : 'No.'} ${reason} Press either one for the next pair.`;
}
$('a').addEventListener('click', () => choose(0));
$('b').addEventListener('click', () => choose(1));
duel();

// Results of the last published run ---------------------------------------------------------------------------------
fetch('results.json').then((reply) => (reply.ok ? reply.json() : Promise.reject())).then((run) => {
  const box = $('live'), numbers = make('div', '', 'numbers');
  for (const [value, text] of [[run.before, 'security advisories waiting before'], [run.after, 'waiting after'],
    [run.cves, 'different CVEs closed'], [`${run.compliant} of ${run.servers}`, 'servers with nothing urgent left']]) {
    const tile = make('div');
    tile.append(make('b', String(value)), make('span', text));
    numbers.append(tile);
  }
  const links = make('p');
  [['dashboard.html', 'Open the full dashboard'], ['patching-review.pptx', 'Slides'], ['compliance.xlsx', 'Workbook']].forEach(([href, text], i) => {
    const link = make('a', text);
    link.href = href;
    links.append(i ? ' · ' : '', link);
  });
  box.replaceChildren(make('p', 'Counted per server, so one advisory on three servers counts three times.'), numbers, links);
}).catch(() => {});
