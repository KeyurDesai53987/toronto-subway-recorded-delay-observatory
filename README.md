# Toronto Subway Recorded-Delay Observatory

A reproducible operational analysis of TTC subway delay records from the official City of Toronto Open Data release. The evidence is frozen to calendar year 2025, so monthly source refreshes cannot silently rewrite the published findings.

![Monthly recorded delay minutes](outputs/monthly_delay_minutes.svg)

## Decision question

Where do TTC-recorded delay events and minutes concentrate by month, line, canonical station, official delay description, and time period—and which patterns warrant deeper operational investigation?

This is deliberately called a **recorded-delay analysis**, not a reliability-rate analysis. The source does not contain scheduled trains, actual service volume, affected riders, counterfactual performance, or economic cost.

## 2025 readout

- **25,737** valid records and **70,768** recorded delay minutes
- **9,095** positive-delay records; **64.7%** of records report zero delay minutes
- Median positive delay: **5 minutes**; p90: **14 minutes**
- Largest 10% of positive-delay records: **39.4%** of recorded delay minutes
- **57** duplicate-fingerprint groups retained because the source has no incident key
- **145** unmatched-code records retained and routed to a review table

Exact regenerated findings and limitations are in [outputs/findings.md](outputs/findings.md).

## Analytical views

### Monthly trend

![Monthly recorded delay minutes](outputs/monthly_delay_minutes.svg)

Monthly totals show movement within one complete calendar year without comparing full and partial years.

### Clock-hour-normalized time periods

![Recorded delay minutes per clock hour](outputs/time_period_rate.svg)

The source periods have unequal lengths: AM/PM peak are four hours, midday/evening five, and overnight six. This view divides each period’s annual total by its clock hours across all 365 days. It corrects bucket duration, but not scheduled train frequency.

### Canonical station concentration

![Canonical stations with the most recorded delay minutes](outputs/top_stations.svg)

Station rankings use only records explicitly identified as stations. Yards, route spans, tunnels, and other locations remain separate. Every transformation is inspectable in `outputs/station_alias_audit.csv`; raw labels are never overwritten.

### Cause frequency versus severity

![Cause frequency versus positive-event severity](outputs/cause_frequency_vs_severity.svg)

The scatter separates two questions that a single ranking hides: how often a cause has a positive-delay record, and the median duration of those positive records. It does not collapse them into an arbitrary composite score.

### Line and cause totals

![Recorded delay minutes by line grouping](outputs/delay_minutes_by_line.svg)

![Delay descriptions with the most recorded minutes](outputs/top_causes.svg)

Line totals describe recorded minutes, not comparative reliability. Longer or more frequently operated lines can accumulate more exposure.

## Data decisions and problems solved

### Mixed complete and partial years

The downloaded resource currently covers January 2025 through June 2026. The published analysis fixes 2025-01-01 through 2025-12-31 and records that window in code and provenance metadata.

### 819 inconsistent location labels

The source includes platform annotations, line suffixes, spelling variants, route spans, yards, and future-line locations. The pipeline:

1. preserves `station_raw`;
2. classifies station versus non-station locations;
3. removes only explicit station/platform suffixes;
4. applies a short, code-reviewed set of factual aliases;
5. publishes all raw-to-canonical mappings and record counts.

Uncertain labels are not silently forced onto a station.

### Zero-minute records

Dropping zero-minute rows would understate logged-event frequency; mixing them into event severity without explanation would understate duration. Aggregates therefore report record count, positive record count/share, all-record median, positive-record median, and positive-record p90 separately.

### Dictionary drift

Three recorded codes are absent from the downloaded TTC dictionary. `outputs/unmatched_code_review.csv` shows counts and one-character dictionary candidates, including the visible `PUTO`/`PUT0` inconsistency. Candidates are not automatically accepted.

### Similar rows with different source IDs

The pipeline reports both duplicate-fingerprint group count and excess-row count. It retains every row because the source does not define those records as duplicate incidents.

### Official-file encoding

Some dictionary descriptions contain UTF-8 text decoded as Latin-1. The display layer repairs those sequences; the downloaded file remains unchanged and checksum-verifiable.

## Reproducibility and quality gates

Requires Python 3.10+ and no third-party packages.

```bash
python3 src/analyze.py
python3 -m unittest discover -s tests -v
python3 src/verify.py
```

Or, where `make` is available:

```bash
make all
```

GitHub Actions repeats regeneration, eight tests, checksum verification, output reconciliation, and a clean-diff check on every push and pull request.

## Evidence inventory

- `data/raw/` — official downloaded files, unchanged
- `data/source_manifest.json` — source URLs, retrieval date, licence, hashes, and fixed window
- `outputs/metrics.json` — headline and data-quality metrics
- `outputs/by_month.csv`, `by_line.csv`, `by_time_period.csv` — analytical slices
- `outputs/top_stations.csv`, `top_causes.csv` — investigation rankings
- `outputs/station_alias_audit.csv` — every location mapping and its method
- `outputs/unmatched_code_review.csv` — unresolved code anomalies and candidate matches
- `outputs/invalid_rows.csv` — validation exceptions; header-only when there are none
- `src/analyze.py` — validation, canonicalization, analysis, and SVG generation
- `src/verify.py` — explicit checksum and reconciliation failures that remain active under `python -O`
- `tests/test_analysis.py` — transformations, observed variants, boundaries, and empty-output behavior

## Interpretation boundary

These records describe logged TTC delay events. Rankings identify operational investigation queues; they do not establish root cause, affected passenger volume, system reliability, or the return from an intervention.

## Source and licence

Source: [TTC Subway Delay Data — City of Toronto Open Data](https://open.toronto.ca/dataset/ttc-subway-delay-data/), published by the Toronto Transit Commission. Data is used under the [Open Government Licence — Toronto](https://open.toronto.ca/open-data-licence/). Exact resource URLs and SHA-256 hashes are in `data/source_manifest.json`.
