# 2025 findings

## Executive readout

- The official source contains **40,656** records from 2025-01-01 through 2026-06-30; the fixed 2025 window contains **25,737 valid records**.
- TTC records sum to **70,768 delay minutes**. This is recorded event duration, not a reliability rate, passenger-minutes, or economic loss.
- **9,095 records** have positive delay minutes; **64.7%** record zero minutes.
- Among positive-delay records, median delay is **5.0 minutes** and p90 is **14.0 minutes**.
- The largest 10% of positive-delay records account for **39.4%** of recorded delay minutes.
- Station processing reduces **819 raw location labels** to **80 station labels** while keeping non-station locations separate and publishing every mapping.
- **145 rows (0.56%)** use codes absent from the downloaded dictionary. The review table surfaces one-character candidates without automatically relabeling them.
- **57 duplicate-fingerprint groups** contain **57 excess rows**; all remain because the source does not define an incident key.

## Interpretation boundaries

The analysis describes logged TTC delay records. Line totals are not reliability rates because scheduled trains and service exposure are absent. Clock-hour normalization corrects unequal time buckets but not unequal train frequency. Rankings identify investigation priorities, not causal effects or investment returns.
