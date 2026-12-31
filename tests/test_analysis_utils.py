import json
import unittest
from pathlib import Path

import pandas as pd

from analysis_utils import (
    check_panel_completeness,
    check_unit_consistency,
    compare_region_names,
    fit_linear_regression,
    prepare_data,
)


ROOT = Path(__file__).resolve().parents[1]


class PrepareDataTests(unittest.TestCase):
    def test_project_dataset_is_complete_and_matches_map_names(self):
        source = pd.read_csv(ROOT / "data" / "jabar_2021_2025.csv")
        frame, quality = prepare_data(source)
        with (ROOT / "Provinsi Jawa Barat-KAB_KOTA.geojson").open(
            encoding="utf-8"
        ) as geojson_file:
            geojson = json.load(geojson_file)
        geo_names = [
            feature["properties"]["kab_kota"]
            for feature in geojson["features"]
        ]
        quality = compare_region_names(
            quality,
            frame["kab_kota"].unique(),
            geo_names,
        )

        self.assertEqual(len(frame), 135)
        self.assertTrue(quality["is_valid"])
        self.assertEqual(quality["duplicate_region_year"], 0)
        self.assertEqual(quality["missing_from_map"], [])
        self.assertEqual(quality["extra_in_map"], [])

    def test_cleaning_preserves_rows_and_reports_quality_issues(self):
        source = pd.DataFrame({
            "kab_kota": [" Bandung ", "Bandung", "Bogor"],
            "tahun": [2024, 2024, 2024],
            "ipm": [72.0, 73.0, 102.0],
            "pdrb": [100.0, None, 200.0],
            "kemiskinan": [8.0, 7.0, 6.0],
            "penduduk": [1000, 1100, 1200],
        })

        frame, quality = prepare_data(source)

        self.assertEqual(len(frame), len(source))
        self.assertEqual(frame.iloc[0]["kab_kota"], "Bandung")
        self.assertEqual(quality["normalized_names"], 1)
        self.assertEqual(quality["missing_by_column"]["pdrb"], 1)
        self.assertEqual(quality["duplicate_region_year"], 1)
        self.assertEqual(quality["invalid_ranges"]["ipm"], 1)
        self.assertFalse(quality["is_valid"])

    def test_completeness_detects_missing_region_year(self):
        frame = pd.DataFrame({
            "kab_kota": ["Bandung", "Bandung"],
            "tahun": [2024, 2025],
            "ipm": [73.0, 74.0],
            "pdrb": [100.0, 110.0],
            "kemiskinan": [8.0, 7.5],
            "penduduk": [1000, 1050],
        })

        completeness = check_panel_completeness(frame, ["Bandung", "Bogor"])

        self.assertEqual(completeness["expected_observations"], 4)
        self.assertEqual(completeness["observed_observations"], 2)
        self.assertEqual(completeness["missing_combination_count"], 2)

    def test_types_units_and_missing_values_are_consistent(self):
        source = pd.read_csv(ROOT / "data" / "raw" / "jabar_2021_2025.csv")
        frame, quality = prepare_data(source)
        with (ROOT / "data" / "provenance.json").open(
            encoding="utf-8"
        ) as metadata_file:
            metadata = json.load(metadata_file)

        units = check_unit_consistency(frame, metadata)

        self.assertTrue(units["is_valid"])
        self.assertTrue(all(
            check["type_numeric"]
            for check in units["checks"].values()
        ))
        self.assertEqual(sum(quality["missing_by_column"].values()), 0)
        self.assertEqual(quality["duplicate_region_year"], 0)

    def test_project_outlier_flags_are_preserved_for_manual_review(self):
        source = pd.read_csv(ROOT / "data" / "raw" / "jabar_2021_2025.csv")
        _, quality = prepare_data(source)

        self.assertEqual(sum(quality["outlier_counts"].values()), 20)
        self.assertTrue(all(
            record["review_status"] == "needs_manual_source_review"
            for record in quality["outlier_records"]
        ))

    def test_raw_and_processed_data_preserve_statistical_values(self):
        raw = pd.read_csv(ROOT / "data" / "raw" / "jabar_2021_2025.csv")
        processed = pd.read_csv(ROOT / "data" / "processed" / "jabar_2021_2025.csv")
        _, quality = prepare_data(processed)

        raw_normalized = raw.copy()
        raw_normalized["kab_kota"] = raw_normalized["kab_kota"].astype("string").str.strip()
        raw_normalized = raw_normalized.sort_values(
            ["tahun", "kab_kota"], kind="mergesort"
        ).reset_index(drop=True)
        raw_normalized = raw_normalized[
            ["kab_kota", "tahun", "ipm", "pdrb", "kemiskinan", "penduduk"]
        ]

        self.assertEqual(len(raw_normalized), len(processed))
        pd.testing.assert_frame_equal(
            raw_normalized,
            processed,
            check_dtype=False,
        )
        self.assertTrue(quality["is_valid"])


class RegressionTests(unittest.TestCase):
    def test_estimates_multiple_predictors_and_reports_diagnostics(self):
        frame = pd.DataFrame({
            "kab_kota": ["A", "B", "C", "D", "E", "F"],
            "tahun": [2025] * 6,
            "x1": [1, 2, 3, 4, 5, 6],
            "x2": [3, 1, 4, 2, 6, 5],
            "y": [7.2, 4.9, 10.1, 7.8, 13.2, 11.8],
        })

        result = fit_linear_regression(frame, "y", ["x1", "x2"])

        self.assertEqual(result["observations"], 6)
        self.assertGreaterEqual(result["r_squared"], 0)
        self.assertEqual(len(result["coefficients"]), 3)
        self.assertEqual(len(result["predictions"]), 6)

    def test_rejects_collinear_predictors(self):
        frame = pd.DataFrame({
            "kab_kota": ["A", "B", "C", "D", "E"],
            "tahun": [2025] * 5,
            "x1": [1, 2, 3, 4, 5],
            "x2": [2, 4, 6, 8, 10],
            "y": [2, 3, 6, 8, 11],
        })

        with self.assertRaisesRegex(ValueError, "saling bergantung"):
            fit_linear_regression(frame, "y", ["x1", "x2"])


if __name__ == "__main__":
    unittest.main()
