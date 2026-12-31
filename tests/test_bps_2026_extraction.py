import unittest

from extract_bps_2026 import _parse_indonesian_number, extract_publications


class IndonesianNumberParsingTests(unittest.TestCase):
    def test_parses_indonesian_thousands_and_decimal_markers(self):
        self.assertEqual(_parse_indonesian_number("5.427,07"), (5427.07, "numeric"))
        self.assertEqual(_parse_indonesian_number("3.848,67"), (3848.67, "numeric"))
        self.assertEqual(_parse_indonesian_number("158.495"), (158495.0, "numeric"))

    def test_preserves_missing_source_markers_as_missing(self):
        for value in ("...", "NA", "�", "–", ""):
            with self.subTest(value=value):
                self.assertEqual(
                    _parse_indonesian_number(value),
                    (None, "missing_in_source"),
                )

    def test_keeps_source_decimal_dot_distinct_from_grouping(self):
        self.assertEqual(
            _parse_indonesian_number("829.19"),
            (829.19, "source_decimal_dot"),
        )

    def test_does_not_guess_malformed_numbers(self):
        self.assertEqual(
            _parse_indonesian_number("483.64.4"),
            (None, "unparsed_source_value"),
        )


class PublicationExtractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = extract_publications(write_outputs=False)

    def test_selected_tables_have_verified_geographic_coverage(self):
        validation = self.result["validation"]
        self.assertEqual(validation["status"], "passed_with_warnings")
        self.assertEqual(len(self.result["observations"]), 4206)
        self.assertEqual(validation["duplicate_observations"], 0)
        regional_tables = [
            table for table in validation["tables"]
            if table["table_no"] != "4.6.1"
        ]
        logical_table_count = len({
            (table["source_id"], table["table_no"])
            for table in validation["tables"]
        })
        self.assertEqual(logical_table_count, 20)
        self.assertEqual(len(regional_tables), 23)
        self.assertTrue(all(table["regional_coverage"] == 27 for table in regional_tables))

    def test_sanitation_and_drinking_water_values_match_source_periods(self):
        observations = self.result["observations"]
        expected = {
            ("4_3_8_improved_sanitation", "Bogor", "2020"): 53.36,
            ("4_3_8_improved_sanitation", "Jawa Barat", "2025"): 76.20,
            ("4_3_9_improved_drinking_water", "Bogor", "2022"): 92.28,
            ("4_3_9_improved_drinking_water", "Jawa Barat", "2025"): 95.84,
        }
        for (table_key, region_name, year), value in expected.items():
            row = next(
                item for item in observations
                if item["table_key"] == table_key
                and item["region_name"] == region_name
                and item["observation_period"] == year
            )
            self.assertEqual(row["value"], value)
            self.assertEqual(row["value_status"], "numeric")
        for table_key, expected_rows in (
            ("4_3_8_improved_sanitation", 168),
            ("4_3_9_improved_drinking_water", 112),
        ):
            table_rows = [row for row in observations if row["table_key"] == table_key]
            self.assertEqual(len(table_rows), expected_rows)
            self.assertEqual(
                {row["source_pdf_page"] for row in table_rows},
                {343 if "sanitation" in table_key else 344},
            )

    def test_education_and_health_facility_tables_keep_source_missing_cells(self):
        observations = self.result["observations"]
        expected = {
            ("4_1_15_education_facilities", "villages_with_primary_school", "Bogor", "2021"): 435,
            ("4_1_15_education_facilities", "villages_with_university", "Jawa Barat", "2025"): 481,
            ("4_2_1_health_facilities", "villages_with_public_health_center", "Jawa Barat", "2025"): 1102,
        }
        for (table_key, indicator_id, region_name, year), value in expected.items():
            row = next(
                item for item in observations
                if item["table_key"] == table_key
                and item["indicator_id"] == indicator_id
                and item["region_name"] == region_name
                and item["observation_period"] == year
            )
            self.assertEqual(row["value"], value)
            self.assertEqual(row["value_status"], "numeric")

        missing_health_cell = next(
            row for row in observations
            if row["table_key"] == "4_2_1_health_facilities"
            and row["indicator_id"] == "villages_with_maternity_hospital"
            and row["region_name"] == "Bogor"
            and row["observation_period"] == "2025"
        )
        self.assertEqual(missing_health_cell["source_value"], "...")
        self.assertEqual(missing_health_cell["value_status"], "missing_in_source")

        for table_key, expected_rows in (
            ("4_1_15_education_facilities", 420),
            ("4_2_1_health_facilities", 588),
        ):
            table_rows = [row for row in observations if row["table_key"] == table_key]
            self.assertEqual(len(table_rows), expected_rows)
            self.assertEqual(
                len({
                    row["region_name"] for row in table_rows
                    if row["region_type"] in {"kabupaten", "kota"}
                }),
                27,
            )

    def test_missing_and_review_values_are_not_treated_as_verified(self):
        observations = self.result["observations"]
        february_tpt = next(
            row for row in observations
            if row["table_key"] == "3_2_16_unemployment_labor_force"
            and row["indicator_id"] == "unemployment_rate"
            and row["region_name"] == "Bogor"
            and row["observation_period"] == "2024-Februari"
        )
        self.assertEqual(february_tpt["value_status"], "missing_in_source")
        expenditure_flag = next(
            row for row in observations
            if row["table_key"] == "11_3_monthly_expenditure"
            and row["indicator_id"] == "monthly_food_expenditure"
            and row["region_name"] == "Indramayu"
            and row["observation_period"] == "2024"
        )
        self.assertEqual(expenditure_flag["value_status"], "source_decimal_dot")
        self.assertEqual(expenditure_flag["source_value"], "852.44")

    def test_comparable_manual_values_are_reported_without_replacement(self):
        comparisons = self.result["comparison"]
        self.assertEqual(len(comparisons), 324)
        self.assertTrue(all(
            row["comparison_status"] == "same"
            for row in comparisons
        ))

    def test_cross_publication_overlap_conflict_is_flagged_not_selected(self):
        overlaps = self.result["cross_table_overlaps"]
        counts = self.result["validation"]["cross_table_overlaps"]
        self.assertEqual(counts, {
            "pairs": 54,
            "same": 53,
            "different": 1,
            "both_missing": 0,
            "needs_review": 0,
        })
        conflict = next(
            row for row in overlaps
            if row["comparison_status"] == "different"
        )
        self.assertEqual(conflict["indicator_id"], "population_sex_ratio")
        self.assertEqual(conflict["region_name"], "Kota Banjar")
        self.assertEqual(conflict["observation_period"], "2025")
        self.assertEqual({conflict["left_value"], conflict["right_value"]}, {100.72, 100.7})
        self.assertEqual(
            {conflict["left_source_id"], conflict["right_source_id"]},
            {"dda_2026", "statda_2026"},
        )
        self.assertIn("tidak ada nilai yang dipilih", conflict["note"])
        flagged_rows = [
            row for row in self.result["observations"]
            if row["indicator_id"] == "population_sex_ratio"
            and row["region_name"] == "Kota Banjar"
            and row["observation_period"] == "2025"
        ]
        self.assertEqual(len(flagged_rows), 2)
        self.assertEqual(
            {row["value_status"] for row in flagged_rows},
            {"cross_table_conflict"},
        )
        self.assertEqual(
            {row["value"] for row in flagged_rows},
            {100.72, 100.7},
        )


if __name__ == "__main__":
    unittest.main()
