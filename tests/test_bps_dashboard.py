import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]


class BpsDashboardIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(
            str(ROOT / "app.py"),
            default_timeout=120,
        ).run()

    def test_dashboard_uses_bps_sources_and_available_periods(self):
        self.assertFalse(self.app.exception)
        hero = next(
            item.value for item in self.app.markdown
            if 'class="page-hero"' in str(item.value)
        )
        self.assertIn("<h1 id=\"page-hero-title\">Jawa Barat dalam Angka</h1>", hero)
        self.assertIn('class="page-hero-image-wrap"', hero)
        self.assertIn("BPS Jawa Barat · Publikasi 2026", hero)
        self.assertIn("27 kabupaten/kota", hero)
        self.assertNotIn('class="page-hero-credit"', hero)
        self.assertNotIn("Gunawan Kartapranata", hero)
        self.assertNotIn("CC BY-SA", hero)

        summary_year = next(
            item for item in self.app.selectbox if item.label == "Tahun ringkasan"
        )
        self.assertEqual(
            [str(value) for value in summary_year.options],
            ["2025"],
        )

        map_options = self.app.selectbox(
            key="dashboard_bps_map_indicator"
        ).options
        trend_options = self.app.selectbox(
            key="dashboard_bps_trend_indicator"
        ).options
        self.assertIn("Keluhan kesehatan", map_options)
        self.assertIn("Sanitasi layak", map_options)
        self.assertIn("Air minum layak", map_options)
        self.assertNotIn("Tabel 4.2.1", map_options)
        self.assertEqual(list(map_options), list(trend_options))

        rendered_markdown = "\n".join(str(item.value) for item in self.app.markdown)
        self.assertNotIn("angka sangat sementara", rendered_markdown)
        self.assertIn("proyeksi penduduk", rendered_markdown)
        self.assertIn("BPS 2026 · 27 kab/kota", rendered_markdown)
        self.assertNotIn("Status validasi tersedia", rendered_markdown)
        self.assertNotIn("Hash ekstrak", rendered_markdown)
        self.assertNotIn("Audit tumpang-tindih antar-tabel", rendered_markdown)
        self.assertNotIn("Konflik antar-publikasi yang tercatat", rendered_markdown)
        self.assertNotIn("Dataset manual · atribusi BPS belum terverifikasi", rendered_markdown)
        self.assertEqual(
            rendered_markdown.count("provinsi-jawa-barat-dalam-angka-2026.html"),
            1,
        )
        self.assertEqual(
            rendered_markdown.count("Provinsi Jawa Barat Dalam Angka 2026"),
            1,
        )

        metadata = next(
            frame.value for frame in self.app.dataframe
            if "Nama indikator" in frame.value.columns
        )
        self.assertEqual(len(metadata), len(map_options))
        self.assertEqual(metadata["Nama indikator"].nunique(), len(map_options))
        self.assertEqual(
            list(metadata.columns),
            [
                "Nama indikator",
                "Nomor tabel",
                "Halaman publikasi (PDF)",
                "Satuan",
                "Periode data",
                "Status",
            ],
        )
        self.assertTrue(metadata.iloc[:, :5].notna().all().all())
        self.assertTrue(metadata["Status"].notna().all())
        self.assertTrue(metadata["Status"].str.contains("BPS 2026").any())
        self.assertTrue(metadata["Status"].str.contains("proyeksi").any())
        notes = next(
            frame.value for frame in self.app.dataframe
            if "Catatan metodologi/sumber" in frame.value.columns
        )
        self.assertEqual(len(notes), 9)
        self.assertFalse(
            notes["Catatan metodologi/sumber"]
            .str.contains("angka sangat sementara", case=False)
            .any()
        )
        self.assertFalse(any(
            "Tabel kiri" in frame.value.columns
            for frame in self.app.dataframe
        ))

        self.app.selectbox(key="dashboard_bps_map_indicator").set_value("IPM")
        self.app.run()
        ipm_periods = self.app.selectbox(
            key="dashboard_bps_map_period"
        ).options
        self.assertEqual(
            [str(period).split(" · ", 1)[0] for period in ipm_periods],
            ["2022", "2023", "2024", "2025"],
        )

        self.app.selectbox(key="dashboard_bps_map_indicator").set_value("TPT")
        self.app.run()
        tpt_periods = self.app.selectbox(
            key="dashboard_bps_map_period"
        ).options
        self.assertEqual(
            [str(period).split(" · ", 1)[0] for period in tpt_periods],
            ["2024-Agustus", "2025-Agustus"],
        )
        self.assertEqual(self.app.exception, [])

    def test_all_fourteen_pages_remain_navigable(self):
        primary = self.app.radio(key="primary_navigation")
        self.assertEqual(
            list(primary.options),
            ["Beranda", "Sejarah", "Wilayah", "Analisis", "Data"],
        )

        def assert_page_renders():
            self.assertFalse(self.app.exception)
            hero = next(
                str(item.value) for item in self.app.markdown
                if 'class="page-hero"' in str(item.value)
            )
            self.assertIn('class="page-hero-image-wrap"', hero)
            self.assertIn('class="page-hero-eyebrow"', hero)
            self.assertNotIn("data-page-hero=", hero)

        for section in ("Sejarah", "Wilayah"):
            self.app.radio(key="primary_navigation").set_value(section)
            self.app.run()
            assert_page_renders()
            if section == "Sejarah":
                history_html = "\n".join(
                    str(item.value) for item in self.app.markdown
                )
                self.assertIn('class="portal-nav-brand"', history_html)
                self.assertIn('class="portal-status-pill">BPS 2026', history_html)
                self.assertIn(
                    '<h1 id="page-hero-title">Sejarah Jawa Barat</h1>',
                    history_html,
                )
                history_hero = next(
                    item.value for item in self.app.markdown
                    if 'class="page-hero"' in str(item.value)
                )
                self.assertIn('class="page-hero-image-wrap"', history_hero)
                self.assertNotIn("data-page-hero=", history_hero)
                self.assertIn('class="history-pullquote"', history_html)
                self.assertEqual(
                    history_html.count('class="history-place"'),
                    3,
                )

        self.app.radio(key="primary_navigation").set_value("Analisis")
        self.app.run()
        analysis_options = [
            "Eksplorasi Data",
            "Regresi Linear",
            "Analisis Klaster",
            "Runtun Waktu",
            "Peringkat wilayah",
            "Tren indikator",
        ]
        self.assertEqual(
            list(self.app.radio(key="analysis_navigation").options),
            analysis_options,
        )
        for option in analysis_options:
            self.app.radio(key="analysis_navigation").set_value(option)
            self.app.run()
            assert_page_renders()

        self.app.radio(key="primary_navigation").set_value("Data")
        self.app.run()
        data_options = [
            "Tabel statistik",
            "Data BPS resmi",
            "Validasi data",
            "Laporan & ekspor",
            "Sumber & definisi",
        ]
        self.assertEqual(
            list(self.app.radio(key="data_navigation").options),
            data_options,
        )
        for option in data_options:
            self.app.radio(key="data_navigation").set_value(option)
            self.app.run()
            assert_page_renders()
            if option == "Validasi data":
                rendered_markdown = "\n".join(
                    str(item.value) for item in self.app.markdown
                )
                self.assertIn("Validasi Ekstrak BPS 2026", rendered_markdown)
                self.assertIn("validation-warning-list", rendered_markdown)
                self.assertIn("Tabel 11.3", rendered_markdown)
                self.assertIn("54 pasangan · 53 sama · 1 berbeda · 0 perlu tinjauan", rendered_markdown)
                self.assertTrue(any(
                    "Tabel A" in frame.value.columns
                    for frame in self.app.dataframe
                ))
                self.assertTrue(any(
                    "SHA-256 provenance" in frame.value.columns
                    for frame in self.app.dataframe
                ))


if __name__ == "__main__":
    unittest.main()
