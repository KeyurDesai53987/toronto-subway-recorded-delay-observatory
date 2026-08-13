#!/usr/bin/env python3
"""Reproducible analysis of official TTC subway recorded-delay data."""

from __future__ import annotations

import csv
import html
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "outputs"
START = "2025-01-01"
END = "2025-12-31"

PERIOD_HOURS = {
    "AM peak (06-10)": 4,
    "Midday (10-15)": 5,
    "PM peak (15-19)": 4,
    "Evening (19-24)": 5,
    "Overnight (00-06)": 6,
}

# Explicit factual aliases for observed abbreviations or two source labels that
# refer to the same TTC interchange. Rules below handle only formatting suffixes.
STATION_OVERRIDES = {
    "BLOOR STATION": "BLOOR-YONGE STATION",
    "YONGE STATION": "BLOOR-YONGE STATION",
    "SHEPPARD STATION": "SHEPPARD-YONGE STATION",
    "VMC STATION": "VAUGHAN METROPOLITAN CENTRE STATION",
    "VAUGHAN MC STATION": "VAUGHAN METROPOLITAN CENTRE STATION",
    "ST. GEORGE STATION": "ST GEORGE STATION",
    "ST GEORGE YU STATION": "ST GEORGE STATION",
    "ST. CLAIR STATION": "ST CLAIR STATION",
    "ST. CLAIR WEST STATION": "ST CLAIR WEST STATION",
    "ST. ANDREW STATION": "ST ANDREW STATION",
    "ST. PATRICK STATION": "ST PATRICK STATION",
    "HWY 407 STATION": "HIGHWAY 407 STATION",
    "MAIN STATION": "MAIN STREET STATION",
    "NORTH YORK CTR STATION": "NORTH YORK CENTRE STATION",
    "NORTH YORK STATION": "NORTH YORK CENTRE STATION",
    "KENENDY STATION": "KENNEDY STATION",
    "KENNEDY ECLRT STATION": "KENNEDY STATION",
    "KILPING ( STATION": "KIPLING STATION",
    "LANDSDOWNE STATION": "LANSDOWNE STATION",
    "OLD MILLS STATION": "OLD MILL STATION",
    "QUEENS PARK STATION": "QUEEN'S PARK STATION",
    "SHEPPARD YONGE STATION": "SHEPPARD-YONGE STATION",
    "WELLSELEY STATION": "WELLESLEY STATION",
    "WILSO STATION": "WILSON STATION",
    "YORKDLAE STATION": "YORKDALE STATION",
}

REQUIRED_DELAY_COLUMNS = {
    "_id", "Date", "Time", "Day", "Station", "Code", "Min Delay",
    "Min Gap", "Bound", "Line", "Vehicle",
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"missing header: {path}")
        return list(reader)


def repair_mojibake(value: str) -> str:
    """Repair UTF-8-as-Latin-1 sequences present in the official code CSV."""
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
    """Group observed TTC line labels while retaining the source value."""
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


def canonical_station(raw: str) -> tuple[str, str, str]:
    """Return canonical label, location type, and auditable mapping method.

    Only labels that explicitly contain STATION or PLATFORM are classified as
    stations. Yards, tunnels, route spans, and other descriptions remain
    non-station locations instead of being forced onto a station.
    """
    value = " ".join(raw.upper().strip().split())
    if not value:
        return "UNSPECIFIED LOCATION", "unspecified", "missing"
    if re.search(r"\bTO\b", value) or value == "VARIOUS STATION":
        return value, "non-station", "preserved route-span or multi-location label"

    platform = re.match(r"^(.+?)\s+PLATFORM(?:\s|$)", value)
    if " STATION" not in value and platform:
        value = platform.group(1) + " STATION"
        method = "platform suffix removed"
    elif " STATION" in value:
        value = value.split(" STATION", 1)[0] + " STATION"
        method = "station suffix removed"
    else:
        return value, "non-station", "preserved non-station location"

    value = re.sub(r"\s+(YUS|BD|SHP)\s+STATION$", " STATION", value)
    if value in STATION_OVERRIDES:
        return STATION_OVERRIDES[value], "station", "explicit override"
    return value, "station", method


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
        positive = [value for value in delays if value > 0]
        result.append({
            key: label,
            "records": len(group),
            "positive_delay_records": len(positive),
            "positive_record_share": round(len(positive) / len(group), 4),
            "recorded_delay_minutes": sum(delays),
            "median_delay_all_records": round(statistics.median(delays), 1),
            "median_delay_positive_records": round(statistics.median(positive), 1) if positive else 0,
            "p90_delay_positive_records": round(percentile(positive, 0.9), 1) if positive else 0,
        })
    return sorted(result, key=lambda r: (-int(r["recorded_delay_minutes"]), str(r[key])))


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str] | None = None) -> None:
    columns = fieldnames or (list(rows[0]) if rows else [])
    if not columns:
        raise ValueError(f"fieldnames required for empty output: {path}")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def wrap_label(label: str, max_chars: int = 34) -> list[str]:
    words, lines, current = label.split(), [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and len(candidate) > max_chars:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines[:2]


def svg_bar(path: Path, title: str, rows: list[tuple[str, float]], note: str, unit: str = "minutes") -> None:
    width, left, top, bar_h, gap = 1200, 390, 112, 34, 24
    height = top + len(rows) * (bar_h + gap) + 96
    max_value = max((v for _, v in rows), default=1)
    plot_w = width - left - 110
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{html.escape(title)}</title><desc id="desc">{html.escape(note)}</desc>',
        '<rect width="100%" height="100%" fill="#f8fafc"/>',
        f'<text x="45" y="48" font-family="Arial" font-size="27" font-weight="700" fill="#0f172a">{html.escape(title)}</text>',
        f'<text x="45" y="78" font-family="Arial" font-size="14" fill="#475569">{html.escape(note)}</text>',
    ]
    for index, (label, value) in enumerate(rows):
        y = top + index * (bar_h + gap)
        bar_w = 0 if max_value == 0 else value / max_value * plot_w
        lines = wrap_label(label)
        text_y = y + 14 if len(lines) > 1 else y + 22
        parts.append(f'<text x="{left - 18}" y="{text_y}" text-anchor="end" font-family="Arial" font-size="14" fill="#1e293b">')
        for line_index, line in enumerate(lines):
            dy = 0 if line_index == 0 else 17
            parts.append(f'<tspan x="{left - 18}" dy="{dy}">{html.escape(line)}</tspan>')
        parts.append('</text>')
        parts.extend([
            f'<rect x="{left}" y="{y}" width="{bar_w:.1f}" height="{bar_h}" rx="4" fill="#c2410c"/>',
            f'<text x="{left + bar_w + 9:.1f}" y="{y + 23}" font-family="Arial" font-size="14" fill="#334155">{value:,.1f} {html.escape(unit)}</text>',
        ])
    parts.append(f'<text x="45" y="{height - 28}" font-family="Arial" font-size="12" fill="#64748b">Source: TTC via City of Toronto Open Data. Fixed analysis window: 2025.</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def svg_scatter(path: Path, rows: list[dict[str, object]]) -> None:
    """Plot frequency against positive-event severity without a composite score."""
    selected = sorted(rows, key=lambda row: int(row["recorded_delay_minutes"]), reverse=True)[:12]
    width, height, left, right, top, bottom = 1200, 760, 105, 55, 100, 95
    plot_w, plot_h = width - left - right, height - top - bottom
    max_x = max(int(r["positive_delay_records"]) for r in selected)
    max_y = max(float(r["median_delay_positive_records"]) for r in selected)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Cause frequency versus positive-delay severity</title>',
        '<desc id="desc">Top twelve causes by total recorded delay minutes. Horizontal position is positive-delay record count; vertical position is median minutes among positive-delay records.</desc>',
        '<rect width="100%" height="100%" fill="#f8fafc"/>',
        '<text x="45" y="48" font-family="Arial" font-size="27" font-weight="700" fill="#0f172a">Cause frequency versus event severity</text>',
        '<text x="45" y="76" font-family="Arial" font-size="14" fill="#475569">Neither axis is passenger impact; labels are official TTC descriptions.</text>',
        f'<line x1="{left}" y1="{top + plot_h}" x2="{left + plot_w}" y2="{top + plot_h}" stroke="#64748b"/>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_h}" stroke="#64748b"/>',
        f'<text x="{left + plot_w / 2}" y="{height - 28}" text-anchor="middle" font-family="Arial" font-size="14">Positive-delay record count</text>',
        f'<text x="24" y="{top + plot_h / 2}" transform="rotate(-90 24 {top + plot_h / 2})" text-anchor="middle" font-family="Arial" font-size="14">Median positive-delay minutes</text>',
    ]
    for index, row in enumerate(selected):
        x = left + int(row["positive_delay_records"]) / max_x * plot_w
        y = top + plot_h - float(row["median_delay_positive_records"]) / max_y * plot_h
        label = str(row["code_description"])
        short = label if len(label) <= 28 else label[:27] + "…"
        anchor = "end" if x > left + plot_w * 0.72 else "start"
        dx = -8 if anchor == "end" else 8
        dy = -8 if index % 2 == 0 else 18
        parts.extend([
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="#c2410c" opacity="0.82"><title>{html.escape(label)}</title></circle>',
            f'<text x="{x + dx:.1f}" y="{y + dy:.1f}" text-anchor="{anchor}" font-family="Arial" font-size="11" fill="#334155">{html.escape(short)}</text>',
        ])
    parts.append('</svg>')
    path.write_text("\n".join(parts), encoding="utf-8")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    raw_rows = read_csv(RAW / "ttc_subway_delays_since_2025.csv")
    code_rows = read_csv(RAW / "code_descriptions.csv")
    if not raw_rows or set(raw_rows[0]) != REQUIRED_DELAY_COLUMNS:
        missing = sorted(REQUIRED_DELAY_COLUMNS - set(raw_rows[0] if raw_rows else {}))
        raise ValueError(f"delay schema mismatch; missing={missing}")
    code_counts = Counter(row["CODE"].strip() for row in code_rows)
    duplicate_codes = sorted(code for code, count in code_counts.items() if count > 1)
    if duplicate_codes:
        raise ValueError(f"duplicate dictionary codes: {duplicate_codes}")
    code_map = {row["CODE"].strip(): repair_mojibake(row["DESCRIPTION"].strip()) for row in code_rows}

    window = [row for row in raw_rows if START <= row["Date"] <= END]
    clean: list[dict[str, object]] = []
    invalid: list[dict[str, str]] = []
    alias_counts: Counter[tuple[str, str, str, str]] = Counter()
    for row in window:
        try:
            timestamp = datetime.strptime(row["Date"] + " " + row["Time"], "%Y-%m-%d %H:%M")
            delay, gap = int(row["Min Delay"]), int(row["Min Gap"])
            if delay < 0 or gap < 0:
                raise ValueError("negative duration")
        except (ValueError, KeyError) as error:
            invalid.append({"record_id": row.get("_id", ""), "reason": str(error)})
            continue
        station_raw = row["Station"].strip()
        station, location_type, mapping_method = canonical_station(station_raw)
        alias_counts[(station_raw, station, location_type, mapping_method)] += 1
        code = row["Code"].strip()
        clean.append({
            "record_id": row["_id"], "date": row["Date"], "time": row["Time"],
            "month": timestamp.strftime("%Y-%m"), "day": row["Day"],
            "station_raw": station_raw, "station": station,
            "location_type": location_type, "station_mapping_method": mapping_method,
            "code": code, "code_description": code_map.get(code, "UNMATCHED CODE"),
            "delay_minutes": delay, "gap_minutes": gap, "bound": row["Bound"].strip(),
            "line_raw": row["Line"].strip(), "line_group": normalized_line(row["Line"]),
            "vehicle": row["Vehicle"].strip(), "time_period": time_period(row["Time"]),
        })

    delays = [int(row["delay_minutes"]) for row in clean]
    positive = sorted((value for value in delays if value > 0), reverse=True)
    top_n = max(1, math.ceil(len(positive) * 0.10))
    fingerprint_columns = ("date", "time", "station_raw", "code", "delay_minutes", "gap_minutes", "bound", "line_raw", "vehicle")
    fingerprints = Counter(tuple(row[column] for column in fingerprint_columns) for row in clean)
    duplicate_groups = {key: count for key, count in fingerprints.items() if count > 1}
    unmatched = [row for row in clean if row["code_description"] == "UNMATCHED CODE"]
    near_matches = []
    for code in sorted({str(row["code"]) for row in unmatched}):
        candidates = [known for known in code_map if len(known) == len(code) and sum(a != b for a, b in zip(code, known)) == 1]
        near_matches.append({"unmatched_code": code, "records": sum(row["code"] == code for row in unmatched), "one_character_dictionary_candidates": "|".join(candidates)})

    station_rows = [row for row in clean if row["location_type"] == "station"]
    by_line = aggregate(clean, "line_group")
    by_period = aggregate(clean, "time_period")
    calendar_days = (datetime.strptime(END, "%Y-%m-%d") - datetime.strptime(START, "%Y-%m-%d")).days + 1
    for row in by_period:
        hours = PERIOD_HOURS[str(row["time_period"])]
        row["clock_hours_per_day"] = hours
        row["calendar_days"] = calendar_days
        row["records_per_clock_hour"] = round(int(row["records"]) / (hours * calendar_days), 2)
        row["delay_minutes_per_clock_hour"] = round(int(row["recorded_delay_minutes"]) / (hours * calendar_days), 2)
    by_month = sorted(aggregate(clean, "month"), key=lambda row: str(row["month"]))
    by_station = aggregate(station_rows, "station")
    by_cause = aggregate(clean, "code_description")

    metrics = {
        "analysis_start": START, "analysis_end": END,
        "source_rows_all_dates": len(raw_rows),
        "source_min_date": min(row["Date"] for row in raw_rows),
        "source_max_date": max(row["Date"] for row in raw_rows),
        "records_in_window": len(window), "valid_records": len(clean),
        "invalid_records": len(invalid), "recorded_delay_minutes": sum(delays),
        "positive_delay_records": len(positive),
        "zero_delay_records": sum(value == 0 for value in delays),
        "zero_delay_share": sum(value == 0 for value in delays) / len(delays),
        "median_delay_positive_records": statistics.median(positive),
        "p90_delay_positive_records": percentile(positive, 0.9),
        "top_10pct_positive_records_share_of_delay_minutes": sum(positive[:top_n]) / sum(positive),
        "duplicate_fingerprint_groups": len(duplicate_groups),
        "excess_rows_in_duplicate_fingerprint_groups": sum(count - 1 for count in duplicate_groups.values()),
        "unmatched_code_records": len(unmatched),
        "unmatched_codes": dict(Counter(str(row["code"]) for row in unmatched)),
        "missing_bound_records": sum(not row["bound"] for row in clean),
        "missing_line_records": sum(not row["line_raw"] for row in clean),
        "raw_location_labels": len({str(row["station_raw"]) for row in clean}),
        "canonical_station_labels": len({str(row["station"]) for row in station_rows}),
        "station_classified_records": len(station_rows),
        "non_station_location_records": len(clean) - len(station_rows),
    }
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")

    write_csv(OUT / "by_line.csv", by_line)
    write_csv(OUT / "by_time_period.csv", by_period)
    write_csv(OUT / "by_month.csv", by_month)
    write_csv(OUT / "top_stations.csv", by_station[:25])
    write_csv(OUT / "top_causes.csv", by_cause[:25])
    write_csv(OUT / "invalid_rows.csv", invalid, ["record_id", "reason"])
    write_csv(OUT / "unmatched_code_review.csv", near_matches)
    alias_audit = [{"raw_location": key[0], "canonical_location": key[1], "location_type": key[2], "mapping_method": key[3], "records": count} for key, count in alias_counts.items()]
    alias_audit.sort(key=lambda row: (str(row["canonical_location"]), str(row["raw_location"])))
    write_csv(OUT / "station_alias_audit.csv", alias_audit)

    svg_bar(OUT / "delay_minutes_by_line.svg", "Recorded delay minutes by line grouping", [(str(r["line_group"]), float(r["recorded_delay_minutes"])) for r in by_line], "Counts are not reliability rates; service-volume denominators are unavailable.")
    svg_bar(OUT / "time_period_rate.svg", "Recorded delay minutes per clock hour", [(str(r["time_period"]), float(r["delay_minutes_per_clock_hour"])) for r in by_period], "Corrects unequal bucket duration; it is not normalized by scheduled service.", "min/hour")
    svg_bar(OUT / "monthly_delay_minutes.svg", "Monthly recorded delay minutes", [(str(r["month"]), float(r["recorded_delay_minutes"])) for r in by_month], "Calendar trend within the fixed 2025 window.")
    svg_bar(OUT / "top_stations.svg", "Canonical stations with the most recorded delay minutes", [(str(r["station"]), float(r["recorded_delay_minutes"])) for r in by_station[:12]], "Only station-classified records; raw-to-canonical mappings are published.")
    svg_bar(OUT / "top_causes.svg", "Delay descriptions with the most recorded minutes", [(str(r["code_description"]), float(r["recorded_delay_minutes"])) for r in by_cause[:12]], "Official TTC descriptions; long labels are wrapped.")
    svg_scatter(OUT / "cause_frequency_vs_severity.svg", by_cause)

    report = f"""# 2025 findings\n\n## Executive readout\n\n- The official source contains **{len(raw_rows):,}** records from {metrics['source_min_date']} through {metrics['source_max_date']}; the fixed 2025 window contains **{len(clean):,} valid records**.\n- TTC records sum to **{sum(delays):,} delay minutes**. This is recorded event duration, not a reliability rate, passenger-minutes, or economic loss.\n- **{len(positive):,} records** have positive delay minutes; **{metrics['zero_delay_share']:.1%}** record zero minutes.\n- Among positive-delay records, median delay is **{statistics.median(positive):.1f} minutes** and p90 is **{percentile(positive, 0.9):.1f} minutes**.\n- The largest 10% of positive-delay records account for **{metrics['top_10pct_positive_records_share_of_delay_minutes']:.1%}** of recorded delay minutes.\n- Station processing reduces **{metrics['raw_location_labels']:,} raw location labels** to **{metrics['canonical_station_labels']:,} station labels** while keeping non-station locations separate and publishing every mapping.\n- **{len(unmatched):,} rows ({len(unmatched)/len(clean):.2%})** use codes absent from the downloaded dictionary. The review table surfaces one-character candidates without automatically relabeling them.\n- **{metrics['duplicate_fingerprint_groups']:,} duplicate-fingerprint groups** contain **{metrics['excess_rows_in_duplicate_fingerprint_groups']:,} excess rows**; all remain because the source does not define an incident key.\n\n## Interpretation boundaries\n\nThe analysis describes logged TTC delay records. Line totals are not reliability rates because scheduled trains and service exposure are absent. Clock-hour normalization corrects unequal time buckets but not unequal train frequency. Rankings identify investigation priorities, not causal effects or investment returns.\n"""
    (OUT / "findings.md").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
