import csv
import tempfile
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from analyze import canonical_station, normalized_line, percentile, repair_mojibake, time_period, write_csv


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "data" / "raw" / "ttc_subway_delays_since_2025.csv").open(encoding="utf-8-sig", newline="") as handle:
            cls.rows = list(csv.DictReader(handle))

    def test_source_boundaries_use_min_and_max(self):
        dates = [row["Date"] for row in self.rows]
        self.assertEqual(min(dates), "2025-01-01")
        self.assertEqual(max(dates), "2026-06-30")

    def test_observed_line_variants(self):
        observed = {row["Line"] for row in self.rows}
        self.assertIn("YU", observed)
        self.assertIn("BD", observed)
        self.assertEqual(normalized_line("YU"), "Line 1 Yonge-University")
        self.assertEqual(normalized_line("BD"), "Line 2 Bloor-Danforth")
        self.assertEqual(normalized_line("YU/BD"), "Multiple lines")

    def test_observed_station_variants_canonicalize(self):
        observed = {row["Station"] for row in self.rows}
        for value in ("KENNEDY BD STATION", "KENNEDY BD STATION - P"):
            self.assertIn(value, observed)
            self.assertEqual(canonical_station(value)[0], "KENNEDY STATION")
        self.assertEqual(canonical_station("BLOOR STATION")[0], "BLOOR-YONGE STATION")
        self.assertEqual(canonical_station("YONGE BD STATION")[0], "BLOOR-YONGE STATION")

    def test_non_station_location_is_not_forced_to_station(self):
        label, location_type, _ = canonical_station("WILSON YARD")
        self.assertEqual(label, "WILSON YARD")
        self.assertEqual(location_type, "non-station")
        self.assertEqual(canonical_station("UNION TO KING STATION")[1], "non-station")

    def test_time_buckets_cover_observed_boundaries(self):
        self.assertEqual(time_period("06:00"), "AM peak (06-10)")
        self.assertEqual(time_period("15:00"), "PM peak (15-19)")
        self.assertEqual(time_period("00:00"), "Overnight (00-06)")

    def test_percentile(self):
        self.assertEqual(percentile([0, 10], 0.9), 9.0)

    def test_official_dictionary_encoding_repair(self):
        with (ROOT / "data" / "raw" / "code_descriptions.csv").open(encoding="utf-8-sig", newline="") as handle:
            descriptions = [row["DESCRIPTION"] for row in csv.DictReader(handle)]
        observed = next(value for value in descriptions if "â" in value)
        self.assertIn("–", repair_mojibake(observed))

    def test_empty_csv_is_created_with_header(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "empty.csv"
            write_csv(path, [], ["record_id", "reason"])
            self.assertEqual(path.read_text(), "record_id,reason\n")


if __name__ == "__main__":
    unittest.main()
