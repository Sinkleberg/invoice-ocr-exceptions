"""Build the contact-free review board from the independently scored page report."""

from html import escape
import argparse
import json
from pathlib import Path

CSS = """
:root{font-family:"Segoe UI",system-ui,sans-serif;color:#232a22;background:#f4f1e8;font-synthesis:none}
*{box-sizing:border-box}body{margin:0}main{max-width:1260px;margin:auto;padding:30px 25px}
header{background:#172c25;color:#fbfcf5;border-radius:18px;padding:25px 31px 26px;display:grid;grid-template-columns:1fr auto;gap:20px;align-items:end}
h1,h2,h3,p{margin:0}header h1{font-size:46px;letter-spacing:-.055em;line-height:1.05}
header p{font-size:16px;color:#dfebe0;line-height:1.55;margin-top:8px}header .scope{border-left:1px solid #668174;padding-left:16px;line-height:1.5;font-size:13px;color:#d8e6d9}
.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:16px 0}
.metric,.pane{background:#fffdf7;border:1px solid #dcdacf;border-radius:14px;min-width:0}
.metric{padding:13px 17px}.metric b{display:block;color:#17392d;line-height:1;font-size:33px;letter-spacing:-.035em}
.metric span{display:block;color:#4d594e;font-size:13px;margin-top:6px}.grid{display:grid;grid-template-columns:minmax(0,1.42fr) minmax(0,1fr);gap:15px}
.pane{padding:17px 20px}h2{font-size:21px;color:#203629;letter-spacing:-.025em}.intro{font-size:13px;color:#505b51;margin:5px 0 12px;line-height:1.45}
table{border-collapse:collapse;width:100%;text-align:left;font-size:13px}thead th{padding:8px 8px 8px 0;color:#516056;font-size:11px;letter-spacing:.045em;text-transform:uppercase}
tbody tr{border-top:1px solid #e5e1d6}tbody td{padding:9px 8px 9px 0;line-height:1.35;vertical-align:top}
tbody td:first-child{font-variant-numeric:tabular-nums;font-weight:650;color:#284536;white-space:nowrap}.badge{display:inline-block;color:#643813;background:#f8ebd2;border:1px solid #f0dcb1;border-radius:5px;padding:2px 6px;white-space:nowrap;font-size:11px}
figcaption{font-size:12px;font-weight:620;color:#405447;margin:5px 0 7px}figure{margin:0}
figure img{width:100%;height:226px;object-fit:contain;background:#f2f0e7;border:1px solid #e0dfd5;border-radius:8px}
.aside-note{font-size:13px;color:#34493f;line-height:1.45;margin:8px 0 2px}.evidence{border-top:1px solid #e5e1d6;padding-top:12px;margin-top:11px;font-size:13px;color:#435449;line-height:1.45}
.evidence strong{color:#244a37}footer{margin:12px 3px 0;font-size:12px;line-height:1.5;color:#4f5b51}
@media(max-width:840px){.grid{grid-template-columns:1fr}header{grid-template-columns:1fr}header .scope{padding-left:0;border-left:0}}
@media(max-width:485px){main{padding:14px 11px}header{padding:20px 16px}header h1{font-size:34px}.metrics{grid-template-columns:1fr 1fr;gap:8px;margin:12px 0}.pane,.metric{padding:11px}.metric b{font-size:28px}tbody td{padding-right:5px}figure img{height:auto}}
"""

LABELS = {
    "invoice_date_unreadable": "Date",
    "subtotal_unreadable": "subtotal",
    "item_unreadable": "item fields",
    "invoice_arithmetic": "Printed total does not reconcile",
    "total_unreadable": "Total digits missing",
    "line_arithmetic": "Quantity times price differs from the line amount",
    "item_header_missing": "Table missing from partial scan",
}


def result_label(flags):
    if any(flag in {"invoice_date_unreadable", "subtotal_unreadable", "item_unreadable"} for flag in flags):
        observed = [LABELS[flag] for flag in flags]
        return ", ".join(observed) + " held for confirmation"
    return "; ".join(LABELS[flag] for flag in flags)


def build(report):
    stats = report["summary"]
    metrics = [
        (stats["pages"], "Held-out pages"), (stats["cleared_pages"], "Cleared"),
        (stats["held_pages"], "Held for review"), (stats["false_clears"], "False clears"),
    ]
    counters = "".join(f'<article class="metric"><b>{count}</b><span>{name}</span></article>' for count, name in metrics)
    rows = "".join(
        f'<tr><td>{p["page"]:02d}</td><td>{escape(p["invoice_id"] or "Unreadable")}</td>'
        f'<td>{escape(result_label(p["flags"]))}</td><td><span class="badge">Held</span></td></tr>'
        for p in report["pages"] if p["actual"] == "held"
    )
    total = f'${stats["cleared_cents"] / 100:,.2f}'
    return f"""<!doctype html><html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Invoice OCR review</title><style>{CSS}</style></head>
<body><main>
<header>
  <div><h1>Invoice OCR review</h1>
  <p>See which scanned invoices reconcile and which need a human check.</p></div>
  <p class="scope">Fictional invoices<br>One held-out layout<br>Raster-only PDF input</p>
</header>
<section class="metrics" aria-label="Measured holdout results">{counters}</section>
<div class="grid">
  <section class="pane">
    <h2>Page-level review queue</h2>
    <p class="intro">One entry per held page in the original PDF.</p>
    <table aria-label="Held invoice pages">
      <thead><tr><th>Page</th><th>Invoice</th><th>What stopped approval</th><th>Status</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
    <p class="evidence"><strong>{stats['cleared_pages']} of {stats['eligible_pages']} eligible pages cleared</strong> with {stats['cleared_line_items']} verified line items and {total} in reconciled invoice totals.</p>
  </section>
  <section class="pane">
    <h2>Why page 10 stayed in review</h2>
    <p class="intro">The cents are missing from the printed total.</p>
    <figure>
      <figcaption>Page 10 · Original raster crop</figcaption>
      <img src="page-10-excerpt.png" alt="Scanned invoice showing subtotal 90.00, freight 7.50, credit minus 1.50, and a total printed as 96 with the cents obscured">
    </figure>
    <p class="aside-note">The extracted total stayed blank even though the other amounts were readable.</p>
    <p class="evidence"><strong>{stats['correct_controls']} of {stats['controls']} seeded exceptions held</strong> for missing digits, wrong invoice or line arithmetic, and a partial scan.</p>
  </section>
</div>
<footer>Independent scoring compares each source page, printed field and line item against a separate answer key. Results apply to this fictional fixture.</footer>
</main></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8", newline="\n") as out:
        out.write(build(json.loads(args.score.read_text(encoding="utf-8"))))


if __name__ == "__main__":
    main()