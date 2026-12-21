#!/usr/bin/env python3
"""Build a self-contained trade and treasury monitoring dashboard from CSV data."""

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path


REQUIRED_COLUMNS = ("period", "trade_type", "exports_usd_m", "imports_usd_m")
TRADE_TYPES = {"merchandise": "Merchandise", "services": "Services"}


class TradeDataError(ValueError):
    """Raised when source trade data cannot be interpreted safely."""


def load_trade_data(path):
    """Load monthly trade rows and reject malformed or duplicate observations."""
    records = []
    seen = set()
    with Path(path).open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None:
            raise TradeDataError("input CSV is empty")
        missing = [column for column in REQUIRED_COLUMNS if column not in reader.fieldnames]
        if missing:
            raise TradeDataError("missing required columns: " + ", ".join(missing))

        for line_number, row in enumerate(reader, start=2):
            if None in row:
                raise TradeDataError(f"row {line_number} has more fields than the header")
            period = (row["period"] or "").strip()
            if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", period):
                raise TradeDataError(f"row {line_number}: period must use YYYY-MM format")
            type_key = (row["trade_type"] or "").strip().casefold()
            if type_key not in TRADE_TYPES:
                raise TradeDataError(
                    f"row {line_number}: trade_type must be Merchandise or Services"
                )
            trade_type = TRADE_TYPES[type_key]
            key = (period, trade_type)
            if key in seen:
                raise TradeDataError(
                    f"row {line_number}: duplicate observation for {period} {trade_type}"
                )
            seen.add(key)

            values = {}
            for column in ("exports_usd_m", "imports_usd_m"):
                raw = (row[column] or "").strip().replace(",", "")
                try:
                    value = Decimal(raw)
                except InvalidOperation as error:
                    raise TradeDataError(f"row {line_number}: {column} must be numeric") from error
                if not value.is_finite() or value < 0:
                    raise TradeDataError(
                        f"row {line_number}: {column} must be a finite, non-negative value"
                    )
                values[column] = value
            records.append(
                {
                    "period": period,
                    "trade_type": trade_type,
                    "exports_usd_m": values["exports_usd_m"],
                    "imports_usd_m": values["imports_usd_m"],
                }
            )

    if not records:
        raise TradeDataError("input CSV has no trade observations")
    for period in sorted({record["period"] for record in records}):
        types_present = {record["trade_type"] for record in records if record["period"] == period}
        missing_types = set(TRADE_TYPES.values()) - types_present
        if missing_types:
            raise TradeDataError(
                f"{period}: missing {', '.join(sorted(missing_types))} observation"
            )
    return sorted(records, key=lambda row: (row["period"], row["trade_type"]))


def dashboard_data(records):
    periods = defaultdict(dict)
    for record in records:
        periods[record["period"]][record["trade_type"]] = {
            "exports": float(record["exports_usd_m"]),
            "imports": float(record["imports_usd_m"]),
            "balance": float(record["exports_usd_m"] - record["imports_usd_m"]),
        }
    return [
        {
            "period": period,
            "trade": periods[period],
        }
        for period in sorted(periods)
    ]


def build_html(data, source_note):
    payload = json.dumps(
        {"periods": data, "sourceNote": source_note},
        ensure_ascii=True,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Indian trade statistics and illustrative treasury FX sensitivity dashboard">
<title>Trade &amp; Treasury Risk Monitor</title>
<style>
:root{color-scheme:light;--ink:#172b4d;--muted:#667085;--line:#e4e9f0;--blue:#2457d6;--teal:#138a81;--red:#c44949;--paper:#f5f7fb;--white:#fff}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.5 Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}
header{background:#102746;color:white;padding:28px max(24px,calc((100vw - 1200px)/2)) 25px}
.eyebrow{margin:0 0 6px;color:#a8c2f6;text-transform:uppercase;letter-spacing:.13em;font-size:11px;font-weight:700}
h1{font-size:clamp(25px,4vw,36px);line-height:1.15;margin:0 0 7px;letter-spacing:-.03em}
header p{margin:0;color:#d4deed}.wrap{max-width:1200px;margin:0 auto;padding:24px}
.toolbar{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:17px}
label{font-weight:650;font-size:13px}.control{display:flex;align-items:center;gap:9px}
select,input{font:inherit;border:1px solid #ccd5e2;border-radius:8px;background:white;color:var(--ink);padding:8px 10px}
.unit{font-size:12px;color:var(--muted)}
.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:13px}
.card,.panel{background:var(--white);border:1px solid var(--line);border-radius:13px;box-shadow:0 2px 6px #172b4d08}
.card{padding:17px 18px}.card-label{font-size:12px;color:var(--muted);font-weight:650}
.metric{font-size:25px;font-weight:740;letter-spacing:-.035em;margin-top:8px}.sub{font-size:12px;color:var(--muted);margin-top:3px}
.positive{color:var(--teal)}.negative{color:var(--red)}
.section-title{font-size:18px;margin:0 0 3px;letter-spacing:-.02em}.section-copy{margin:0 0 15px;color:var(--muted);font-size:13px}
.charts{display:grid;grid-template-columns:1.25fr 1fr;gap:14px;margin-top:15px}
.panel{padding:19px;margin-top:15px}.charts .panel{margin-top:0}
svg{width:100%;height:auto;overflow:visible}.chart-label{fill:#667085;font-size:11px}.legend{display:flex;gap:17px;font-size:12px;color:var(--muted);margin:8px 0 0}
.dot{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:6px}.note{border-left:3px solid #efb73b;padding:10px 12px;background:#fff8e7;border-radius:0 8px 8px 0;color:#674d13;font-size:12px}
.assumptions{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin:15px 0}
.assumption{padding:12px;background:#f7f9fc;border-radius:9px}.assumption label{display:flex;justify-content:space-between}
input[type=range]{width:100%;padding:0;margin:12px 0 2px;accent-color:var(--blue)}
.assumption input[type=number]{width:100%;margin-top:9px}
.table-wrap{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:right;padding:10px 12px;border-bottom:1px solid var(--line);white-space:nowrap}th:first-child,td:first-child{text-align:left}th{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.05em}
.foot{font-size:12px;color:var(--muted);margin:17px 0 5px}
footer{max-width:1200px;margin:0 auto;padding:0 24px 30px;color:var(--muted);font-size:11px}
@media(max-width:850px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.charts{grid-template-columns:1fr}}
@media(max-width:570px){.wrap{padding:15px}.grid{gap:9px}.card{padding:13px}.metric{font-size:20px}.toolbar{align-items:flex-start;flex-direction:column}.assumptions{grid-template-columns:1fr}}
</style>
</head>
<body>
<header><p class="eyebrow">Group 6 · Treasury &amp; Trade Finance</p><h1>Trade &amp; Treasury Risk Monitor</h1>
<p>Indian merchandise and services trade · USD million · Monthly monitoring</p></header>
<main class="wrap">
<div class="toolbar"><div><strong id="period-label">Selected period</strong><div class="unit">Aggregated across the selected monthly observations</div></div>
<div class="control"><label for="window">View</label><select id="window"><option value="all">All available months</option><option value="12">Latest 12 months</option><option value="6">Latest 6 months</option></select></div></div>
<section class="grid" aria-label="Trade summary metrics">
<article class="card"><div class="card-label">Total exports</div><div class="metric" id="exports">—</div><div class="sub">Merchandise + services</div></article>
<article class="card"><div class="card-label">Total imports</div><div class="metric" id="imports">—</div><div class="sub">Merchandise + services</div></article>
<article class="card"><div class="card-label">Overall trade balance</div><div class="metric" id="balance">—</div><div class="sub">Exports less imports</div></article>
<article class="card"><div class="card-label">Services balance</div><div class="metric" id="services-balance">—</div><div class="sub">Services exports less imports</div></article>
</section>
<section class="charts">
<article class="panel"><h2 class="section-title">Exports &amp; imports trend</h2><p class="section-copy">Monthly total trade by flow; USD billion.</p><div id="flow-chart"></div><div class="legend"><span><i class="dot" style="background:#2457d6"></i>Exports</span><span><i class="dot" style="background:#aab8ca"></i>Imports</span></div></article>
<article class="panel"><h2 class="section-title">Trade balance by category</h2><p class="section-copy">Monthly surplus / deficit; USD billion.</p><div id="balance-chart"></div><div class="legend"><span><i class="dot" style="background:#138a81"></i>Merchandise</span><span><i class="dot" style="background:#e5a839"></i>Services</span></div></article>
</section>
<section class="panel"><h2 class="section-title">Merchandise vs services</h2><p class="section-copy">Cumulative exports, imports and balance for the selected period; USD billion.</p><div class="table-wrap"><table><thead><tr><th>Trade category</th><th>Exports</th><th>Imports</th><th>Balance</th><th>Export mix</th></tr></thead><tbody id="comparison"></tbody></table></div></section>
<section class="panel"><h2 class="section-title">Illustrative FX sensitivity</h2><p class="section-copy">Directional INR revaluation of assumed net USD trade exposure. This is a hypothetical scenario, not a forecast or an estimate of actual treasury P&amp;L.</p>
<div class="note">A positive USD/INR shock means INR depreciation. Export receipts are treated as long USD; import payments as short USD. This simplified model excludes timing differences, natural hedges, forward contracts, options, taxes, and operating responses.</div>
<div class="assumptions">
<div class="assumption"><label for="fx-rate">Base USD/INR <span>₹ per USD</span></label><input id="fx-rate" type="number" min="0.01" step="0.01" value="83"></div>
<div class="assumption"><label for="export-share">Export receipts exposed <output id="export-share-value">25%</output></label><input id="export-share" type="range" min="0" max="100" value="25"></div>
<div class="assumption"><label for="import-share">Import payments exposed <output id="import-share-value">40%</output></label><input id="import-share" type="range" min="0" max="100" value="40"></div>
</div>
<div class="table-wrap"><table><thead><tr><th>USD/INR shock</th><th>Interpretation</th><th>Illustrative INR change</th></tr></thead><tbody id="sensitivity"></tbody></table></div>
<p class="foot">Model: (exposed exports − exposed imports) × base USD/INR × shock %. A positive result is a gain under the stated assumptions; a negative result is a loss. Trade balance and FX revaluation are distinct measures.</p></section>
<section class="panel"><h2 class="section-title">Source &amp; data quality</h2><p class="section-copy" id="source-note"></p><p class="foot">Check that merchandise and services series use consistent units, periods, valuation and revision vintage before combining them. Missing observations should be investigated, not interpreted as zero.</p></section>
</main>
<footer>For analytical demonstration and educational use. Validate source data and treasury assumptions before any reporting or decision.</footer>
<script>
const DATA = """ + payload + """;
const TYPES = ["Merchandise", "Services"];
const COLORS = {Merchandise:"#138a81",Services:"#e5a839"};
const money = n => (n < 0 ? "−" : "") + "$" + Math.abs(n).toLocaleString("en-US",{maximumFractionDigits:1,minimumFractionDigits:1});
const signedMoney = n => (n < 0 ? "−" : n > 0 ? "+" : "") + "₹" + Math.abs(n).toLocaleString("en-IN",{maximumFractionDigits:1,minimumFractionDigits:1}) + "m";
const sum = (rows, key) => rows.reduce((a,r) => a + r[key], 0);
const typeRows = (rows,type) => rows.map(p => p.trade[type]).filter(Boolean);
function selectedPeriods(){const n=document.getElementById("window").value;return n==="all"?DATA.periods:DATA.periods.slice(-Number(n))}
function drawFlow(periods){
 const W=900,H=230,L=48,R=12,T=10,B=33,plot=H-T-B,max=Math.max(1,...periods.map(p=>p.trade.Merchandise.exports+p.trade.Services.exports),...periods.map(p=>p.trade.Merchandise.imports+p.trade.Services.imports))/1000;
 const step=(W-L-R)/Math.max(periods.length,1),bar=Math.min(13,step*.3),base=H-B;
 let s=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Monthly exports and imports in USD billion"><line x1="${L}" y1="${base}" x2="${W-R}" y2="${base}" stroke="#dce3ec"/>`;
 for(let i=0;i<periods.length;i++){const p=periods[i],e=(p.trade.Merchandise.exports+p.trade.Services.exports)/1000,im=(p.trade.Merchandise.imports+p.trade.Services.imports)/1000,x=L+i*step+step/2;
  for(const [j,v,c] of [[0,e,"#2457d6"],[1,im,"#aab8ca"]]){const h=v/max*plot;s+=`<rect x="${x-bar-1+j*(bar+2)}" y="${base-h}" width="${bar}" height="${h}" rx="2" fill="${c}"><title>${p.period}: ${j?"Imports":"Exports"} $${v.toFixed(1)}bn</title></rect>`}
  if(i===0||i===periods.length-1||i%Math.ceil(periods.length/6)===0)s+=`<text class="chart-label" x="${x}" y="${H-8}" text-anchor="middle">${p.period.slice(2)}</text>`;
 }
 for(let j=0;j<=4;j++){const y=T+plot*j/4;s+=`<text class="chart-label" x="${L-7}" y="${y+4}" text-anchor="end">${(max*(1-j/4)).toFixed(0)}</text>`}
 document.getElementById("flow-chart").innerHTML=s+"</svg>";
}
function drawBalance(periods){
 const W=700,H=230,L=43,R=10,T=10,B=33,plot=H-T-B,values=periods.flatMap(p=>TYPES.map(t=>p.trade[t].balance/1000)),lo=Math.min(0,...values),hi=Math.max(0,...values),span=Math.max(1,hi-lo),step=(W-L-R)/Math.max(periods.length,1),base=T+hi/span*plot;
 let s=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Monthly trade balances by category in USD billion"><line x1="${L}" y1="${base}" x2="${W-R}" y2="${base}" stroke="#9eabba"/>`;
 for(let i=0;i<periods.length;i++){const p=periods[i],x=L+i*step+step/2;for(let j=0;j<TYPES.length;j++){const type=TYPES[j],v=p.trade[type].balance/1000,y=T+(hi-v)/span*plot,w=Math.min(10,step*.26);s+=`<rect x="${x-w-1+j*(w+2)}" y="${Math.min(y,base)}" width="${w}" height="${Math.max(1,Math.abs(base-y))}" rx="1" fill="${COLORS[type]}"><title>${p.period} ${type}: $${v.toFixed(1)}bn</title></rect>`}
 if(i===0||i===periods.length-1||i%Math.ceil(periods.length/6)===0)s+=`<text class="chart-label" x="${x}" y="${H-8}" text-anchor="middle">${p.period.slice(2)}</text>`}
 document.getElementById("balance-chart").innerHTML=s+"</svg>";
}
function update(){
 const periods=selectedPeriods(),rows=periods.flatMap(p=>TYPES.map(t=>p.trade[t])),exports=sum(rows,"exports")/1000,imports=sum(rows,"imports")/1000,balance=exports-imports,serviceRows=typeRows(periods,"Services"),serviceBalance=sum(serviceRows,"balance")/1000;
 document.getElementById("period-label").textContent=periods.length?`${periods[0].period} — ${periods[periods.length-1].period}`:"No periods";
 document.getElementById("exports").textContent=money(exports)+"bn";document.getElementById("imports").textContent=money(imports)+"bn";
 const b=document.getElementById("balance");b.textContent=(balance<0?"−":"+")+"$"+Math.abs(balance).toLocaleString("en-US",{maximumFractionDigits:1,minimumFractionDigits:1})+"bn";b.className="metric "+(balance>=0?"positive":"negative");
 const sb=document.getElementById("services-balance");sb.textContent=(serviceBalance<0?"−":"+")+"$"+Math.abs(serviceBalance).toLocaleString("en-US",{maximumFractionDigits:1,minimumFractionDigits:1})+"bn";sb.className="metric "+(serviceBalance>=0?"positive":"negative");
 const totalExports=exports*1000;document.getElementById("comparison").replaceChildren(...TYPES.map(type=>{const r=typeRows(periods,type),e=sum(r,"exports"),im=sum(r,"imports"),tr=document.createElement("tr");[type,money(e/1000),money(im/1000),(e-im<0?"−":"+")+money(Math.abs(e-im)/1000),(totalExports?((e/totalExports)*100):0).toFixed(1)+"%"].forEach((v,i)=>{const td=document.createElement("td");td.textContent=v;if(i===0)td.style.textAlign="left";tr.append(td)});return tr}));
 drawFlow(periods);drawBalance(periods);updateSensitivity(periods);
}
function updateSensitivity(periods){
 const fx=Number(document.getElementById("fx-rate").value),es=Number(document.getElementById("export-share").value)/100,is=Number(document.getElementById("import-share").value)/100;
 document.getElementById("export-share-value").textContent=(es*100).toFixed(0)+"%";document.getElementById("import-share-value").textContent=(is*100).toFixed(0)+"%";
 const e=sum(typeRows(periods,"Merchandise").concat(typeRows(periods,"Services")),"exports"),im=sum(typeRows(periods,"Merchandise").concat(typeRows(periods,"Services")),"imports"),net=e*es-im*is;
 const tbody=document.getElementById("sensitivity");tbody.replaceChildren(...[-10,-5,0,5,10].map(shock=>{const change=fx>0?net*fx*shock/100:0,tr=document.createElement("tr"),values=[(shock>0?"+":"")+shock+"%",shock<0?"INR appreciation":shock>0?"INR depreciation":"No FX move",signedMoney(change)];values.forEach((value,i)=>{const td=document.createElement("td");td.textContent=value;if(i===2)td.className=change>=0?"positive":"negative";tr.append(td)});return tr}));
}
document.getElementById("source-note").textContent=DATA.sourceNote;
document.getElementById("window").addEventListener("change",update);
document.getElementById("fx-rate").addEventListener("input",()=>updateSensitivity(selectedPeriods()));
document.getElementById("export-share").addEventListener("input",()=>updateSensitivity(selectedPeriods()));
document.getElementById("import-share").addEventListener("input",()=>updateSensitivity(selectedPeriods()));
update();
</script>
</body>
</html>
"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Monthly trade CSV path")
    parser.add_argument("--output", default="dashboard.html", help="HTML dashboard output path")
    parser.add_argument(
        "--source-note",
        default="Intended source: Ministry of Commerce and Industry / Department of Commerce official trade statistics. Verify and cite the source release, units, coverage and revision date used for your CSV. The bundled trade_demo.csv contains illustrative synthetic figures only; it is not official data.",
        help="Attribution and data vintage to display on the dashboard",
    )
    args = parser.parse_args(argv)
    try:
        records = load_trade_data(args.input)
        html = build_html(dashboard_data(records), args.source_note)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(html, encoding="utf-8")
    except (OSError, TradeDataError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    print(f"Dashboard written to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
