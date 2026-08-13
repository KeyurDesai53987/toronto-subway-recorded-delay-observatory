#!/usr/bin/env python3
"""Reproducible analysis of official TTC subway delay records."""

from __future__ import annotations

import csv
import html
import json
import math
import statistics
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "outputs"
START = "2025-01-01"
END = "2025-12-31"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def repair_mojibake(value: str) -> str:
    """Repair UTF-8-as-Windows-1252 sequences present in the official code CSV."""
    if "â" not in value:
        return value
    try:
        return value.encode("latin1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return value


def percentile(values: list[int], q: float) -> float:
    """Linear interpolation compatible with the common type-7 percentile."""
    ordered = sorted(values)
    if not ordered:
        return math.nan
    index = (len(ordered) - 1) * q
    lower, upper = math.floor(index), math.ceil(index)
    if lower == upper:
        return float(ordered[lower])
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (index - lower)


def normalized_line(raw: str) -> str:
    """Group observed TTC line labels while retaining the raw column in extracts."""
    value = " ".join(raw.upper().split())
    compact = value.replace(" ", "")
    if not compact:
        return "Unspecified"
    has_yu = "YU" in compact or "LINE1" in compact
    has_bd = "BD" in compact or "BLOORDANFORT" in compact or "LINE2" in compact
    has_shp = "SHP" in compact or "LINE4" in compact
    if sum((has_yu, has_bd, has_shp)) > 1:
        return "Multiple lines"
    if has_yu:
        return "Line 1 Yonge-University"
    if has_bd:
        return "Line 2 Bloor-Danforth"
    if has_shp:
        return "Line 4 Sheppard"
    return "Other recorded label"


def time_period(value: str) -> str:
    hour = int(value.split(":", 1)[0])
    if 6 <= hour < 10:
        return "AM peak (06-10)"
    if 10 <= hour < 15:
        return "Midday (10-15)"
    if 15 <= hour < 19:
        return "PM peak (15-19)"
    if 19 <= hour < 24:
        return "Evening (19-24)"
    return "Overnight (00-06)"


def aggregate(rows: list[dict[str, object]], key: str) -> list[dict[str, object]]:
    grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        grouped[str(row[key])].append(row)
    result = []
    for label, group in grouped.items():
        delays = [int(r["delay_minutes"]) for r in group]
        result.append({
            key: label,
            "records": len(group),
            "positive_delay_records": sum(v > 0 for v in delays),
            "recorded_delay_minutes": sum(delays),
            "median_delay_minutes": round(statistics.median(delays), 1),
            "p90_delay_minutes": round(percentile(delays, 0.9), 1),
        })
    return sorted(result, key=lambda r: (-int(r["recorded_delay_minutes"]), str(r[key])))


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def svg_bar(path: Path, title: str, rows: list[tuple[str, float]], note: str) -> None:
    width, left, top, bar_h, gap = 1100, 330, 105, 30, 17
    height = top + len(rows) * (bar_h + gap) + 90
    max_value = max((v for _, v in rows), default=1)
    plot_w = width - left - 90
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#f8fafc"/>',
        f'<text x="45" y="48" font-family="Arial" font-size="27" font-weight="700" fill="#0f172a">{html.escape(title)}</text>',
        f'<text x="45" y="76" font-family="Arial" font-size="14" fill="#475569">{html.escape(note)}</text>',
    ]
    for index, (label, value) in enumerate(rows):
        y = top + index * (bar_h + gap)
        bar_w = 0 if max_value == 0 else value / max_value * plot_w
        parts.extend([
            f'<text x="{left - 15}" y="{y + 21}" text-anchor="end" font-family="Arial" font-size="14" fill="#1e293b">{html.escape(label)}</text>',
            f'<rect x="{left}" y="{y}" width="{bar_w:.1f}" height="{bar_h}" rx="4" fill="#dc2626"/>',
            f'<text x="{left + bar_w + 9:.1f}" y="{y + 21}" font-family="Arial" font-size="14" fill="#334155">{value:,.0f}</text>',
        ])
    parts.append(f'<text x="45" y="{height - 28}" font-family="Arial" font-size="12" fill="#64748b">Source: Toronto Transit Commission via City of Toronto Open Data. Analysis window: 2025.</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    raw_rows = read_csv(RAW / "ttc_subway_delays_since_2025.csv")
    code_rows = read_csv(RAW / "code_descriptions.csv")
    code_map = {row["CODE"].strip(): repair_mojibake(row["DESCRIPTION"].strip()) for row in code_rows}

    window = [row for row in raw_rows if START <= row["Date"] <= END]
    clean: list[dict[str, object]] = []
    invalid: list[dict[str, str]] = []
    for row in window:
        try:
            datetime.strptime(row["Date"] + " " + row["Time"], "%Y-%m-%d %H:%M")
            delay = int(row["Min Delay"])
            gap = int(row["Min Gap"])
            if delay < 0 or gap < 0:
                raise ValueError("negative duration")
        except (ValueError, KeyError) as error:
            invalid.append({"_id": row.get("_id", ""), "reason": str(error)})
            continue
        code = row["Code"].strip()
        clean.append({
            "record_id": row["_id"],
            "date": row["Date"],
            "time": row["Time"],
            "day": row["Day"],
            "station": row["Station"].strip(),
            "code": code,
            "code_description": code_map.get(code, "UNMATCHED CODE"),
            "delay_minutes": delay,
            "gap_minutes": gap,
            "bound": row["Bound"].strip(),
            "line_raw": row["Line"].strip(),
            "line_group": normalized_line(row["Line"]),
            "vehicle": row["Vehicle"].strip(),
            "time_period": time_period(row["Time"]),
        })

    delays = [int(row["delay_minutes"]) for row in clean]
    positive = sorted((v for v in delays if v > 0), reverse=True)
    top_n = max(1, math.ceil(len(positive) * 0.10))
    exact_keys = [tuple(row[column] for column in ("date", "time", "station", "code", "delay_minutes", "gap_minutes", "bound", "line_raw", "vehicle")) for row in clean]
    unmatched = [row for row in clean if row["code_description"] == "UNMATCHED CODE"]

    metrics = {
        "analysis_start": START,
        "analysis_end": END,
        "source_rows_all_dates": len(raw_rows),
        "source_min_date": min(row["Date"] for row in raw_rows),
        "source_max_date": max(row["Date"] for row in raw_rows),
        "records_in_window": len(window),
        "valid_records": len(clean),
        "invalid_records": len(invalid),
        "recorded_delay_minutes": sum(delays),
        "positive_delay_records": len(positive),
        "zero_delay_records": sum(value == 0 for value in delays),
        "zero_delay_share": sum(value == 0 for value in delays) / len(delays),
        "median_delay_all_records": statistics.median(delays),
        "p90_delay_all_records": percentile(delays, 0.9),
        "median_delay_positive_records": statistics.median(positive),
        "p90_delay_positive_records": percentile(positive, 0.9),
        "top_10pct_positive_records_share_of_delay_minutes": sum(positive[:top_n]) / sum(positive),
        "exact_duplicate_fingerprints": len(exact_keys) - len(set(exact_keys)),
        "unmatched_code_records": len(unmatched),
        "unmatched_codes": dict(Counter(str(row["code"]) for row in unmatched)),
        "missing_bound_records": sum(not row["bound"] for row in clean),
        "missing_line_records": sum(not row["line_raw"] for row in clean),
    }
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")

    by_line = aggregate(clean, "line_group")
    by_period = aggregate(clean, "time_period")
    by_station = aggregate(clean, "station")
    by_cause = aggregate(clean, "code_description")
    write_csv(OUT / "by_line.csv", by_line)
    write_csv(OUT / "by_time_period.csv", by_period)
    write_csv(OUT / "top_stations.csv", by_station[:25])
    write_csv(OUT / "top_causes.csv", by_cause[:25])
    write_csv(OUT / "invalid_rows.csv", invalid)

    svg_bar(OUT / "delay_minutes_by_line.svg", "Recorded delay minutes by line grouping", [(str(r["line_group"]), float(r["recorded_delay_minutes"])) for r in by_line], "Raw line labels are retained; documented rules group observed variants.")
    svg_bar(OUT / "top_stations.svg", "Stations with the most recorded delay minutes", [(str(r["station"]), float(r["recorded_delay_minutes"])) for r in by_station[:12]], "Ranking uses TTC-recorded delay minutes, not estimated passenger impact.")
    svg_bar(OUT / "top_causes.svg", "Delay-code descriptions with the most recorded minutes", [(str(r["code_description"]), float(r["recorded_delay_minutes"])) for r in by_cause[:12]], "Official TTC code descriptions; unmatched codes remain visible in quality metrics.")

    report = f"""# 2025 findings\n\n## Executive readout\n\n- The source contains **{len(raw_rows):,}** records from {metrics['source_min_date']} through {metrics['source_max_date']}; the frozen 2025 window contains **{len(clean):,} valid records**.\n- TTC records sum to **{sum(delays):,} delay minutes**. This is an operational measure, not passenger-minutes or economic loss.\n- **{len(positive):,} records** have positive delay minutes; **{metrics['zero_delay_share']:.1%}** record zero minutes. Zero-minute rows remain in frequency counts because the source includes them.\n- Among positive-delay records, median delay is **{statistics.median(positive):.1f} minutes** and p90 is **{percentile(positive, 0.9):.1f} minutes**.\n- The largest 10% of positive-delay records account for **{metrics['top_10pct_positive_records_share_of_delay_minutes']:.1%}** of recorded delay minutes, showing why severity and frequency need separate views.\n- **{len(unmatched):,} rows ({len(unmatched)/len(clean):.2%})** use three codes absent from the downloaded code dictionary; they are labeled `UNMATCHED CODE`, not guessed.\n\n## Interpretation boundaries\n\nThese records describe logged delay events. They do not provide ridership affected, causal proof, scheduled headways, or counterfactual performance. Station and cause rankings identify where recorded minutes concentrate; they do not by themselves establish root cause or investment return.\n"""
    (OUT / "findings.md").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
