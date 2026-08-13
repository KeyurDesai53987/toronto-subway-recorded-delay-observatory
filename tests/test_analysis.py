import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from analyze import normalized_line, percentile, repair_mojibake, time_period


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ROOT / "data" / "raw" / "ttc_subway_delays_since_2025.csv").open(encoding="utf-8-sig", newline="") as handle:
            cls.rows = list(csv.DictReader(handle))

    def test_source_boundary_is_observed(self):
        self.assertEqual(self.rows[0]["Date"], "2025-01-01")
        self.assertEqual(self.rows[-1]["Date"], "2026-06-30")

    def test_observed_line_variants(self):
        observed = {row["Line"] for row in self.rows}
        self.assertIn("YU", observed)
        self.assertIn("BD", observed)
        self.assertEqual(normalized_line("YU"), "Line 1 Yonge-University")
        self.assertEqual(normalized_line("BD"), "Line 2 Bloor-Danforth")
        self.assertEqual(normalized_line("YU/BD"), "Multiple lines")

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
        repaired = repair_mojibake(observed)
        self.assertNotIn("â", repaired)
        self.assertIn("–", repaired)


if __name__ == "__main__":
    unittest.main()
