# Toronto Transit Reliability Observatory

A reproducible operational analysis of TTC subway delay records, built from the official City of Toronto Open Data release. The published view is frozen to calendar year 2025 so a later monthly source refresh cannot rewrite the findings.

![Recorded delay minutes by line](outputs/delay_minutes_by_line.svg)

## Decision question

Where do TTC-recorded subway delay minutes concentrate by line, station, official delay-code description, and time period—and which apparent patterns are robust enough to prioritize for deeper operational investigation?

This repository does **not** estimate affected riders, economic loss, causal effects, or future performance. The dataset has no passenger exposure or counterfactual fields, so those claims would be unsupported.

## What makes the analysis defensible

- Two official files are checked in unchanged: the delay records and TTC code dictionary.
- `data/source_manifest.json` records source URLs, retrieval date, licence, analysis window, and SHA-256 checksums.
- Raw line labels stay in the cleaned record model; a transparent function groups observed variants for reporting.
- Zero-minute records remain in frequency metrics and are reported separately from positive-delay severity.
- Unknown delay codes are flagged as `UNMATCHED CODE`; no description is inferred.
- Every headline metric is regenerated from the raw files with Python's standard library.

## Analysis path and reasoning

1. **Freeze the window.** Use 2025-01-01 through 2025-12-31 even though the downloaded resource extends into 2026. This prevents monthly refreshes from changing a portfolio claim.
2. **Validate before aggregating.** Parse every date/time and duration, reject negative or malformed values to an exception file, and reconcile valid plus invalid rows to the source-window count.
3. **Keep frequency and severity separate.** A record can have zero delay minutes. Counting records answers a different question from summing minutes.
4. **Join only authoritative labels.** Codes are joined to the TTC dictionary. Missing matches stay explicit so dictionary drift is visible.
5. **Inspect concentration.** Compare line, station, cause, and time-period aggregates; quantify how much recorded delay is carried by the largest positive-delay events.
6. **State the boundary.** Rankings are investigation queues, not proof of root cause or the value of a proposed intervention.

## Results

The generated [findings report](outputs/findings.md) contains the exact readout and interpretation limits.

![Stations with the most recorded delay minutes](outputs/top_stations.svg)

![Delay descriptions with the most recorded minutes](outputs/top_causes.svg)

Machine-readable outputs:

- `outputs/metrics.json` — headline metrics and quality checks
- `outputs/by_line.csv` and `outputs/by_time_period.csv` — operational slices
- `outputs/top_stations.csv` and `outputs/top_causes.csv` — ranked investigation queues
- `outputs/invalid_rows.csv` — records excluded by validation, if any

## Problems encountered and choices made

### Source refreshes mix complete and incomplete periods

The official resource is refreshed monthly and currently includes 2026 records. Using the entire file would make results change on every refresh and compare a full year with a partial year. The analysis therefore fixes one complete calendar year and records that boundary in both code and the source manifest.

### The same line is recorded with multiple labels

Observed values include `YU`, `YUS`, `LINE 1`, `BD`, and combined labels such as `YU/BD`. Replacing raw values would destroy auditability. The pipeline retains `line_raw` and creates a separate documented `line_group`; combined values are classified as `Multiple lines` rather than forced onto one line.

### Zero-minute rows can distort a single “average delay”

Dropping them would understate logged-event frequency; mixing them into severity without explanation would understate event duration. The solution reports all-record and positive-delay metrics separately.

### The code dictionary does not match every record

Three recorded codes are absent from the downloaded dictionary. Guessing meanings would manufacture facts. The pipeline exposes the mismatch count and keeps the label `UNMATCHED CODE`.

### Similar rows are not automatically duplicate incidents

Some different source IDs have the same date, time, station, code, duration, direction, line, and vehicle. That is reported as a duplicate-fingerprint quality signal, but the rows are retained because the TTC source does not provide an incident key or say those records are duplicates.

## Reproduce

Requires Python 3.10+ and no third-party packages.

```bash
make all
```

Equivalent direct commands (useful on macOS when developer tools are unavailable):

```bash
python3 src/analyze.py
python3 -m unittest discover -s tests -v
python3 src/verify.py
```

`make all` regenerates the tables, report, and SVG charts; runs unit tests against the checked-in official data; verifies source checksums; and reconciles aggregate totals with headline metrics.

## Repository map

```text
data/raw/                 official files, unchanged
data/source_manifest.json provenance, licence, hashes, fixed window
src/analyze.py            validation, joins, metrics, tables, SVG charts
src/verify.py             checksum and reconciliation gates
tests/test_analysis.py    boundary and transformation tests
outputs/                  generated evidence and visuals
```

## Data source and licence

Source: [TTC Subway Delay Data — City of Toronto Open Data](https://open.toronto.ca/dataset/ttc-subway-delay-data/), published by the Toronto Transit Commission. Data is used under the [Open Government Licence — Toronto](https://open.toronto.ca/open-data-licence/). See `data/source_manifest.json` for exact resource URLs and hashes.
