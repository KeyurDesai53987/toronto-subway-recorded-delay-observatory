#!/usr/bin/env python3
"""Verify raw-file provenance and generated-output invariants."""

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    manifest = json.loads((ROOT / "data" / "source_manifest.json").read_text())
    for resource in manifest["resources"]:
        actual = sha256(ROOT / resource["path"])
        assert actual == resource["sha256"], f"checksum mismatch: {resource['path']}"

    metrics = json.loads((ROOT / "outputs" / "metrics.json").read_text())
    assert metrics["records_in_window"] == metrics["valid_records"] + metrics["invalid_records"]
    assert metrics["analysis_start"] == manifest["analysis_window"]["start"]
    assert metrics["analysis_end"] == manifest["analysis_window"]["end"]
    with (ROOT / "outputs" / "by_line.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert sum(int(row["records"]) for row in rows) == metrics["valid_records"]
    assert sum(int(row["recorded_delay_minutes"]) for row in rows) == metrics["recorded_delay_minutes"]
    print("verification passed: provenance checksums and output invariants")


if __name__ == "__main__":
    main()

