#!/usr/bin/env python3
"""Verify raw-file provenance, generated artifacts, and reconciliations."""

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_OUTPUTS = {
    "by_line.csv", "by_time_period.csv", "by_month.csv", "top_stations.csv",
    "top_causes.csv", "invalid_rows.csv", "unmatched_code_review.csv",
    "station_alias_audit.csv", "metrics.json", "findings.md",
    "delay_minutes_by_line.svg", "time_period_rate.svg",
    "monthly_delay_minutes.svg", "top_stations.svg", "top_causes.svg",
    "cause_frequency_vs_severity.svg",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    manifest = json.loads((ROOT / "data" / "source_manifest.json").read_text())
    for resource in manifest["resources"]:
        require(sha256(ROOT / resource["path"]) == resource["sha256"], f"checksum mismatch: {resource['path']}")

    missing = sorted(name for name in REQUIRED_OUTPUTS if not (ROOT / "outputs" / name).is_file())
    require(not missing, f"missing generated outputs: {missing}")
    metrics = json.loads((ROOT / "outputs" / "metrics.json").read_text())
    require(metrics["records_in_window"] == metrics["valid_records"] + metrics["invalid_records"], "valid/invalid reconciliation failed")
    require(metrics["analysis_start"] == manifest["analysis_window"]["start"], "start date mismatch")
    require(metrics["analysis_end"] == manifest["analysis_window"]["end"], "end date mismatch")

    for filename in ("by_line.csv", "by_time_period.csv", "by_month.csv"):
        rows = csv_rows(ROOT / "outputs" / filename)
        require(sum(int(row["records"]) for row in rows) == metrics["valid_records"], f"record reconciliation failed: {filename}")
        require(sum(int(row["recorded_delay_minutes"]) for row in rows) == metrics["recorded_delay_minutes"], f"minute reconciliation failed: {filename}")
    station_rows = csv_rows(ROOT / "outputs" / "station_alias_audit.csv")
    require(sum(int(row["records"]) for row in station_rows) == metrics["valid_records"], "station alias audit reconciliation failed")
    require(len(csv_rows(ROOT / "outputs" / "invalid_rows.csv")) == metrics["invalid_records"], "invalid row output mismatch")
    print("verification passed: checksums, artifacts, and aggregate reconciliations")


if __name__ == "__main__":
    main()

