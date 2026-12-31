# SPDX-FileCopyrightText: 2026 Jamie Rowe
# SPDX-License-Identifier: MIT
"""Compliance dashboard, workbook, presentation and summary from one before/after scan."""
import csv
import html
import io
from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.util import Inches, Pt

from .engine import EXPLOITED_DAYS, SLA_DAYS, host_summary

BEFORE, AFTER = "F47230", "257DE0"
INK, MUTED = "191919", "666666"
COLUMNS = ["Server", "Advisory", "Type", "Severity", "Status", "Superseded by", "Issued", "Age (days)", "Overdue",
           "Known exploited", "Accepted by", "Urgent", "CVEs", "Red Hat advisory", "Package", "Installed", "Fixed in"]


def _rows(found):
    for host, findings in found.items():
        for f in findings:
            installed, fixed = f.packages[0]
            yield [host, f.advisory.id, f.advisory.kind, f.advisory.severity, f.status, f.superseded_by,
                   f"{f.advisory.issued:%Y-%m-%d}", f.age, "yes" if f.overdue else "",
                   " ".join(f.exploited), f.accepted, "yes" if f.urgent else "", " ".join(f.advisory.cves),
                   " ".join(f.advisory.red_hat),
                   fixed.name, str(installed.evr), str(fixed.evr)]


def to_csv(found):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(_rows(found))
    return out.getvalue()


def _waiting(summary):
    return summary["outstanding"] + summary["superseded"]


def facts(before, after, record, index):
    first = {h: host_summary(f) for h, f in before.items()}
    last = {h: host_summary(f) for h, f in after.items()}
    total = lambda group, key: sum(s[key] for s in group.values())
    cves = {c for fs in before.values() for f in fs if f.status in ("outstanding", "superseded") and f.advisory.kind == "security"
            for c in f.advisory.cves}
    left = {c for fs in after.values() for f in fs if f.status in ("outstanding", "superseded") and f.advisory.kind == "security"
            for c in f.advisory.cves}
    return {
        "first": first, "last": last, "hosts": list(first), "record": record, "tickets": index,
        "waiting_before": sum(map(_waiting, first.values())), "waiting_after": sum(map(_waiting, last.values())),
        "critical": total(first, "critical"), "important": total(first, "important"),
        "superseded": total(first, "superseded"), "overdue_before": total(first, "overdue"),
        "overdue_after": total(last, "overdue"), "cves_closed": len(cves - left),
        "unavailable": total(last, "unavailable"), "accepted": total(last, "accepted"),
        "exploited_before": len({c for fs in before.values() for f in fs if f.status != "remediated" for c in f.exploited}),
        "exploited_after": len({c for fs in after.values() for f in fs if f.status != "remediated" for c in f.exploited}),
        "compliant_before": sum(s["compliant"] for s in first.values()),
        "compliant_after": sum(s["compliant"] for s in last.values()), "servers": len(first),
        "when": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC",
    }


def write_all(folder, before, after, record, index, health):
    folder.mkdir(parents=True, exist_ok=True)
    data = facts(before, after, record, index)
    (folder / "findings-before.csv").write_text(to_csv(before), encoding="utf-8")
    (folder / "findings-after.csv").write_text(to_csv(after), encoding="utf-8")
    (folder / "summary.md").write_text(_summary(data), encoding="utf-8")
    (folder / "dashboard.html").write_text(_dashboard(data, health), encoding="utf-8")
    _workbook(folder / "compliance.xlsx", data, before, after)
    _slides(folder / "patching-review.pptx", data)


def _summary(d):
    rows = "\n".join(f"| {h} | {_waiting(d['first'][h])} | {_waiting(d['last'][h])} | "
                     f"{'✅ Compliant' if d['last'][h]['compliant'] else '❌ Not compliant'} |" for h in d["hosts"])
    return (f"## Patching result for {d['record']['number']}\n\n"
            f"**{d['compliant_after']} of {d['servers']} servers compliant**, up from {d['compliant_before']}. "
            f"Waiting security advisories went from {d['waiting_before']} to {d['waiting_after']}, "
            f"closing {d['cves_closed']} different CVEs. "
            f"CVEs that attackers are known to use went from {d['exploited_before']} to {d['exploited_after']}.\n\n"
            f"| Server | Waiting before | Waiting after | Result |\n| --- | ---: | ---: | --- |\n{rows}\n\n"
            "Compliant means nothing urgent is open: no Critical, Important or known exploited advisory, unless its risk was accepted. "
            "Counts are per server, so one advisory on three servers counts three times.\n"
            + (f"\n{d['unavailable']} further findings have no fixed build in the enabled repositories. "
               "They are listed as unavailable in findings-after.csv.\n" if d["unavailable"] else "")
            + (f"\n{d['accepted']} findings are accepted risks, listed in exceptions.json.\n" if d["accepted"] else ""))


def _dashboard(d, health):
    top = max([_waiting(s) for s in d["first"].values()] + [1])
    bars, table = [], []
    for h in d["hosts"]:
        a, b = d["first"][h], d["last"][h]
        name = html.escape(h)

        def bar(kind, s):
            tip = (f"{name}, {kind}: {_waiting(s)} waiting ({s['critical']} Critical, {s['important']} Important, "
                   f"{s['moderate']} Moderate, {s['low']} Low)")
            return (f'<div class="track" tabindex="0" data-tip="{tip}"><i class="{kind}" '
                    f'style="width:{_waiting(s) / top * 86:.1f}%"></i><b>{_waiting(s)}</b></div>')
        bars.append(f'<div class="row"><span>{name}</span><div>{bar("before", a)}{bar("after", b)}</div></div>')
        state = '<td class="good">&#10003; Compliant</td>' if b["compliant"] else '<td class="bad">&#10007; Not compliant</td>'
        info = health.get(h, {})
        table.append(f"<tr><th scope=row>{name}</th>{state}<td>{html.escape(info.get('os') or '')}</td>"
                     f"<td>{a['critical']}</td><td>{a['important']}</td><td>{a['superseded']}</td>"
                     f"<td>{_waiting(b)}</td><td>{b['remediated']}</td><td>{info.get('app_status', '')}</td></tr>")
    tickets = "".join(f"<tr><th scope=row>{t['ticket']}</th><td>{t['advisory']}</td><td>{t['severity']}</td><td>{'yes' if t['exploited'] else ''}</td>"
                      f"<td>{t['servers']}</td><td>{t['kind']}</td><td>{t['state']}</td></tr>" for t in d["tickets"])
    log = "".join(f"<tr><td>{e['time']}</td><td>{e['state']}</td><td>{html.escape(e['note'])}</td></tr>"
                  for e in d["record"]["log"])
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Discovery Bay patching dashboard</title>
<style>
:root{{color-scheme:light dark;--page:#e9f3f4;--card:#fff;--ink:#16384a;--muted:#3f5f6d;--line:#bcd6d9;--before:#e5875a;--after:#3f9aa6;--good:#1f6249;--bad:#8d3f2e}}
@media(prefers-color-scheme:dark){{:root{{--page:#111;--card:#191919;--ink:#efefef;--muted:#9c9c9c;--line:#333;--before:#e76624;--after:#338ced;--good:#0aac23;--bad:#ff8a80}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--page);color:var(--ink);font:16px/1.5 system-ui,sans-serif}}
main{{max-width:1080px;margin:auto;padding:32px 20px}}h1{{margin:0;font-size:28px}}h2{{font-size:19px;margin:0 0 12px}}p{{margin:4px 0 16px;color:var(--muted)}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:12px}}
section,.tile{{background:var(--card);border:1px solid var(--line);border-radius:24px;padding:20px 22px}}section{{margin-bottom:12px;overflow-x:auto}}
.tile strong{{display:block;font-size:32px;line-height:1.2}}.tile span{{color:var(--muted);font-size:14px}}
.row{{display:grid;grid-template-columns:170px 1fr;gap:12px;align-items:center;margin:14px 0;font-size:14px}}
.track{{display:flex;align-items:center;gap:8px;height:16px;margin:2px 0;outline-offset:2px}}.track i{{display:block;height:12px;border-radius:6px;min-width:2px}}.track b{{font-weight:500}}
.before{{background:var(--before)}}.after{{background:var(--after)}}.key{{display:flex;gap:18px;font-size:14px;color:var(--muted)}}.key i{{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px}}
table{{border-collapse:collapse;width:100%;font-size:14px}}td,th{{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);white-space:nowrap}}thead th{{color:var(--muted);font-weight:500}}tbody th{{font-weight:500}}
.good{{color:var(--good)}}.bad{{color:var(--bad)}}
#tip{{position:fixed;display:none;max-width:320px;background:var(--ink);color:var(--card);padding:6px 10px;border-radius:6px;font-size:13px;pointer-events:none}}
@media(max-width:600px){{.row{{grid-template-columns:1fr;gap:2px}}}}
</style></head><body><main>
<h1>Discovery Bay patching dashboard</h1><p>{d['record']['number']}, {d['when']}</p>
<div class="tiles">
<div class="tile"><strong>{d['compliant_after']} of {d['servers']}</strong><span>servers compliant, was {d['compliant_before']}</span></div>
<div class="tile"><strong>{d['waiting_after']}</strong><span>security advisories waiting, was {d['waiting_before']}</span></div>
<div class="tile"><strong>{d['cves_closed']}</strong><span>different CVEs closed</span></div>
<div class="tile"><strong>{d['exploited_after']}</strong><span>CVEs attackers are known to use, was {d['exploited_before']}</span></div>
<div class="tile"><strong>{d['overdue_after']}</strong><span>past their deadline, was {d['overdue_before']}</span></div></div>
<section><h2>Security advisories waiting on each server</h2>
<div class="key"><span><i class="before"></i>Before patching</span><span><i class="after"></i>After patching</span></div>{''.join(bars)}</section>
<section><h2>Servers</h2><table><thead><tr><th>Server</th><th>Result</th><th>System now</th><th>Critical<br>before</th><th>Important<br>before</th><th>Superseded<br>before</th><th>Waiting<br>now</th><th>Remediated<br>now</th><th>App</th></tr></thead><tbody>{''.join(table)}</tbody></table></section>
<section><h2>Vulnerability tickets</h2><table><thead><tr><th>Ticket</th><th>Advisory</th><th>Severity</th><th>Known<br>exploited</th><th>Servers</th><th>Finding</th><th>State</th></tr></thead><tbody>{tickets}</tbody></table></section>
<section><h2>Change log</h2><table><thead><tr><th>Time</th><th>State</th><th>Note</th></tr></thead><tbody>{log}</tbody></table></section>
<p>Compliant means nothing urgent is open: no Critical, Important or known exploited advisory, unless its risk was accepted. Deadlines from the day an advisory is issued: known exploited {EXPLOITED_DAYS} days, Critical {SLA_DAYS['Critical']} days, Important {SLA_DAYS['Important']}, Moderate {SLA_DAYS['Moderate']}, Low {SLA_DAYS['Low']}. These are practice values.{' ' + str(d['unavailable']) + ' further findings have no fixed build in the enabled repositories.' if d['unavailable'] else ''}</p>
</main><div id="tip" role="status"></div><script>
const tip=document.getElementById('tip');
document.querySelectorAll('[data-tip]').forEach(e=>{{
const show=(x,y)=>{{tip.textContent=e.dataset.tip;tip.style.display='block';tip.style.left=Math.min(x+12,innerWidth-tip.offsetWidth-8)+'px';tip.style.top=(y+14)+'px'}};
e.onmousemove=v=>show(v.clientX,v.clientY);e.onfocus=()=>{{const r=e.getBoundingClientRect();show(r.left,r.bottom)}};e.onmouseleave=e.onblur=()=>tip.style.display='none'}});
</script></body></html>
"""


def _workbook(path, d, before, after):
    book = Workbook()
    sheet = book.active
    sheet.title = "Compliance"
    head = ["Server", "Waiting before", "Waiting after", "Critical before", "Important before", "Superseded before",
            "Overdue before", "Remediated after", "Compliant after"]
    sheet.append(head)
    for h in d["hosts"]:
        a, b = d["first"][h], d["last"][h]
        sheet.append([h, _waiting(a), _waiting(b), a["critical"], a["important"], a["superseded"], a["overdue"],
                      b["remediated"], "Yes" if b["compliant"] else "No"])
    end = sheet.max_row
    sheet.append(["Total"] + [f"=SUM({get_column_letter(c)}2:{get_column_letter(c)}{end})" for c in range(2, 9)]
                 + [f'=COUNTIF(I2:I{end},"Yes")/COUNTA(I2:I{end})'])
    sheet.cell(end + 1, 9).number_format = "0%"
    for cell in sheet[end + 1]:
        cell.font = Font(bold=True)
    chart = BarChart()
    chart.type, chart.title = "bar", "Security advisories waiting, before and after"
    chart.add_data(Reference(sheet, min_col=2, max_col=3, min_row=1, max_row=end), titles_from_data=True)
    chart.set_categories(Reference(sheet, min_col=1, min_row=2, max_row=end))
    for series, color in zip(chart.series, (BEFORE, AFTER)):
        series.graphicalProperties.solidFill = color
    chart.y_axis.delete = chart.x_axis.delete = False
    chart.height, chart.width = 9, 22
    sheet.add_chart(chart, f"A{end + 4}")
    for title, found in (("Before", before), ("After", after)):
        page = book.create_sheet(title)
        page.append(COLUMNS)
        for row in _rows(found):
            page.append(row)
        page.auto_filter.ref = page.dimensions
    for page in book:
        page.freeze_panes = "B2"
        for cell in page[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1F3864")
            cell.alignment = Alignment(wrap_text=True, vertical="center")
        for column in page.columns:
            longest = max(len(str(c.value or "")) for c in column if not str(c.value or "").startswith("="))
            page.column_dimensions[column[0].column_letter].width = min(44, max(11, longest + 2))
    book.save(path)


def _slides(path, d):
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)

    def text(slide, left, top, width, lines, size=20, color=INK, bold=False):
        frame = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(0.5)).text_frame
        frame.word_wrap = True
        for i, line in enumerate(lines if isinstance(lines, list) else [lines]):
            p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            p.text = line
            p.space_after = Pt(10)
            p.font.size, p.font.bold, p.font.name = Pt(size), bold, "Calibri"
            p.font.color.rgb = RGBColor.from_string(color)

    def slide(title):
        page = deck.slides.add_slide(deck.slide_layouts[5])
        page.shapes.title.left, page.shapes.title.top = Inches(0.7), Inches(0.45)
        page.shapes.title.width, page.shapes.title.height = Inches(11.9), Inches(1.0)
        p = page.shapes.title.text_frame.paragraphs[0]
        p.text = title
        p.alignment = 1
        p.font.size, p.font.bold, p.font.name = Pt(30), True, "Calibri"
        p.font.color.rgb = RGBColor.from_string("1F3864")
        return page

    every = d["compliant_after"] == d["servers"]
    page = slide(f"{'All' if every else d['compliant_after']} {d['servers'] if every else 'of ' + str(d['servers'])} "
                 "servers meet the patching standard")
    tiles = [(f"{d['compliant_after']} of {d['servers']}", f"servers compliant, was {d['compliant_before']}"),
             (str(d["waiting_after"]), f"security advisories waiting, was {d['waiting_before']}"),
             (str(d["cves_closed"]), "different CVEs closed"),
             (str(d["overdue_after"]), f"past their deadline, was {d['overdue_before']}")]
    for i, (big, small) in enumerate(tiles):
        text(page, 0.7 + i * 3.05, 2.4, 2.8, big, 48, AFTER, True)
        text(page, 0.7 + i * 3.05, 3.5, 2.7, small, 18, MUTED)
    text(page, 0.7, 5.6, 11.5, f"Linux patching review, change {d['record']['number']}, {d['when']}. Compliant means "
         "nothing urgent is open.", 14, MUTED)

    page = slide(f"Waiting security advisories fell from {d['waiting_before']} to {d['waiting_after']}")
    data = CategoryChartData()
    data.categories = list(reversed(d["hosts"]))
    data.add_series("Before patching", [_waiting(d["first"][h]) for h in reversed(d["hosts"])])
    data.add_series("After patching", [_waiting(d["last"][h]) for h in reversed(d["hosts"])])
    chart = page.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.7), Inches(1.5), Inches(11.9), Inches(5.5),
                                  data).chart
    chart.has_legend, chart.legend.position, chart.legend.include_in_layout = True, XL_LEGEND_POSITION.TOP, False
    chart.font.size = Pt(14)
    chart.value_axis.visible = chart.value_axis.has_major_gridlines = False
    chart.plots[0].gap_width, chart.plots[0].overlap, chart.plots[0].has_data_labels = 60, -10, True
    for series, color in zip(chart.plots[0].series, (BEFORE, AFTER)):
        series.format.fill.solid()
        series.format.fill.fore_color.rgb = RGBColor.from_string(color)

    page = slide("The most urgent findings, and how each one ended")
    shown = d["tickets"][:9]
    table = page.shapes.add_table(len(shown) + 1, 5, Inches(0.7), Inches(1.6), Inches(11.9), Inches(0.45)).table
    cells = [["Ticket", "Advisory", "Severity", "Finding", "State"]] + [
        [t["ticket"], t["advisory"], t["severity"], t["kind"].capitalize(), t["state"]] for t in shown]
    for r, row in enumerate(cells):
        for c, value in enumerate(row):
            cell = table.cell(r, c)
            cell.text = value
            cell.text_frame.paragraphs[0].font.size = Pt(16)
            if r == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = RGBColor.from_string("1F3864")

    ending = d["record"]["log"][-1]["note"]
    stopped = ending.startswith("Not successful")
    page = slide("Where the change stopped" if stopped else "How the servers stayed stable")
    text(page, 0.7, 1.7, 11.5, [ending, "No further server was patched after the failed check."] if stopped else [
        "Dev was patched first. Production could not start until every dev server passed.",
        "Production was patched one server at a time.",
        "Each server was checked before and after: application, services, ports, failed units, dependencies.",
        f"{d['superseded']} findings were superseded: a newer advisory already carried the fix, so they needed no "
        "separate work.",
        "Every step is in the change record, with the backout plan ready."], 22)

    page = slide("What comes next")
    left = d["waiting_after"]
    text(page, 0.7, 1.7, 11.5, [
        f"Close the {left} advisories still waiting." if left else "Keep the count at zero with a monthly patching cycle.",
        "Patch known exploited flaws within 7 days, Critical within 15 and Important within 30, and report the misses.",
        "Move more servers from manual patching to automated jobs.",
        "Review the oldest release for an upgrade plan before its support ends."], 22)
    deck.save(path)
