from __future__ import annotations

import csv
import hashlib
import itertools
import json
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pdfplumber


ROOT = Path(__file__).resolve().parent
RAW_PDF_DIR = ROOT / "data" / "raw" / "bps_publications"
RAW_OUTPUT_DIR = ROOT / "data" / "raw" / "bps_2026"
PROCESSED_DIR = ROOT / "data" / "processed" / "bps_2026"
MANIFEST_PATH = ROOT / "data" / "provenance_bps_2026.json"
MANUAL_DATA_PATH = ROOT / "data" / "raw" / "jabar_2021_2025.csv"
OBSERVATIONS_PATH = PROCESSED_DIR / "observations.csv"
COMPARISON_PATH = PROCESSED_DIR / "manual_comparison.csv"
OVERLAP_AUDIT_PATH = PROCESSED_DIR / "cross_table_overlap_audit.csv"
VALIDATION_PATH = PROCESSED_DIR / "validation.json"

PUBLICATIONS: dict[str, dict[str, Any]] = {
    "dda_2026": {
        "title": "Provinsi Jawa Barat Dalam Angka 2026",
        "publication_number": "32000.26003",
        "catalog_number": "1102001.32",
        "release_date": "2026-02-27",
        "revision_date": "2026-03-10",
        "url": (
            "https://jabar.bps.go.id/id/publication/2026/02/27/"
            "2f027354da10870634aa1648/"
            "provinsi-jawa-barat-dalam-angka-2026.html"
        ),
        "download_url": (
            "https://webapi.bps.go.id/download.php?f="
            "AQAD30AKu703L5JnLTjJAf4Tce453hPp3q9h4mlwOyUGR9bPwEoHAYlDTyA1v4_v"
            "LL9G7X_S_DT0kJJ_4RQbW8a72a3lvUacXuqApmamCppOtFX32EPJJmtu6pUSN4-W"
            "ErEV0tvr8MsQyCJb2d7dlnbbMoHt-JBYG6oDTJzNVpKWc9qNtkCN82m5x8doaPcu"
            "XsdftbbnMVWFZ66y5AtNQ3jxjXcCoPEn7tV9GWLc3bwIc1SqMh3NjgbDBx_8ILoO"
            "WUTd9BVgC4RuQZXphVJEy1KfYuSLhG9OmTpajbdI1CyRy4PzdL-Y6cHytbj4UjlhPw"
        ),
        "file_name": "provinsi-jawa-barat-dalam-angka-2026.pdf",
        "sha256": "8402fdd884206a8c0c74c82ff973439b49103e127ea32393abf28b1c9df9a60d",
        "printed_page_offset": 56,
    },
    "statda_2026": {
        "title": "Statistik Daerah Provinsi Jawa Barat 2026",
        "publication_number": "32000.26039",
        "catalog_number": "1101002.32",
        "release_date": "2026-09-28",
        "revision_date": "2026-10-06",
        "url": (
            "https://jabar.bps.go.id/id/publication/2026/09/28/"
            "0df044e45e8771a2d46bd523/"
            "statistik-daerah-provinsi-jawa-barat-2026.html"
        ),
        "download_url": (
            "https://webapi.bps.go.id/download.php?f="
            "AQADW60bpdz3HsrHepMHA6uFd3vg_0g2Tfv6UuwtT773jIKe6YTtjieBVHQAyHsh"
            "H07IqnvWScEZ2PgApqHyzJ-DbS62jvwjztw5hGj0f9WUApQLTA4utuWiUepu4Jcv6f"
            "U8w4mOKe_iS_HBlshCExsCl0aBY1JDUqNgfcyKt0tyqrjtY8oicU5aPoYSODKvv4s"
            "rYQGOBpOKp21LKFl8z6fUKeLMLVMOiNkITgyPOkokuba5UAXgPFWmLrDKgDBlPRMW"
            "STP2wMkRvcaauGdGfEUqR0GNYatk6m8Xo29LHfG_kpKGoDEKT2742eLzQ1kjjiovV-Fa"
        ),
        "file_name": "statistik-daerah-provinsi-jawa-barat-2026.pdf",
        "sha256": "f52324e0c994790b74bf560f10be329c23ddff2cb4705090918a37ba5888132f",
        "printed_page_offset": 18,
    },
}

REGION_ORDER = [
    ("Bogor", "Bogor", "kabupaten"),
    ("Sukabumi", "Sukabumi", "kabupaten"),
    ("Cianjur", "Cianjur", "kabupaten"),
    ("Bandung", "Bandung", "kabupaten"),
    ("Garut", "Garut", "kabupaten"),
    ("Tasikmalaya", "Tasikmalaya", "kabupaten"),
    ("Ciamis", "Ciamis", "kabupaten"),
    ("Kuningan", "Kuningan", "kabupaten"),
    ("Cirebon", "Cirebon", "kabupaten"),
    ("Majalengka", "Majalengka", "kabupaten"),
    ("Sumedang", "Sumedang", "kabupaten"),
    ("Indramayu", "Indramayu", "kabupaten"),
    ("Subang", "Subang", "kabupaten"),
    ("Purwakarta", "Purwakarta", "kabupaten"),
    ("Karawang", "Karawang", "kabupaten"),
    ("Bekasi", "Bekasi", "kabupaten"),
    ("Bandung Barat", "Bandung Barat", "kabupaten"),
    ("Pangandaran", "Pangandaran", "kabupaten"),
    ("Bogor", "Kota Bogor", "kota"),
    ("Sukabumi", "Kota Sukabumi", "kota"),
    ("Bandung", "Kota Bandung", "kota"),
    ("Cirebon", "Kota Cirebon", "kota"),
    ("Bekasi", "Kota Bekasi", "kota"),
    ("Depok", "Kota Depok", "kota"),
    ("Cimahi", "Kota Cimahi", "kota"),
    ("Tasikmalaya", "Kota Tasikmalaya", "kota"),
    ("Banjar", "Kota Banjar", "kota"),
]


def _column(
    index: int,
    indicator_id: str,
    indicator_name: str,
    unit: str,
    period: str,
    year: int | None = None,
    reference_period: str = "",
    note: str = "",
) -> dict[str, Any]:
    return {
        "index": index,
        "indicator_id": indicator_id,
        "indicator_name": indicator_name,
        "unit": unit,
        "period": period,
        "year": year,
        "reference_period": reference_period,
        "note": note,
    }


TABLE_SPECS: list[dict[str, Any]] = [
    {
        "source_id": "dda_2026",
        "table_key": "3_1_1_population",
        "table_no": "3.1.1",
        "title": (
            "Jumlah Penduduk, Laju Pertumbuhan Penduduk, Distribusi "
            "Persentase Penduduk, Kepadatan Penduduk, dan Rasio Jenis Kelamin "
            "Penduduk Menurut Kabupaten/Kota di Provinsi Jawa Barat, "
            "2020, 2025 dan 2026"
        ),
        "pages": [{
            "pdf_page": 177,
            "columns": [
                _column(1, "population_thousand", "Jumlah penduduk", "ribu jiwa", "2020", 2020),
                _column(2, "population_thousand", "Jumlah penduduk", "ribu jiwa", "2025", 2025),
                _column(3, "population_thousand", "Jumlah penduduk", "ribu jiwa", "2026", 2026),
            ],
        }],
        "note": "Nilai 2025–2026 merupakan proyeksi; satuan tabel adalah ribu jiwa.",
    },
    {
        "source_id": "dda_2026",
        "table_key": "3_1_1_growth",
        "table_no": "3.1.1",
        "title": "Laju Pertumbuhan Penduduk Menurut Kabupaten/Kota",
        "pages": [{
            "pdf_page": 178,
            "columns": [
                _column(1, "population_growth", "Laju pertumbuhan penduduk", "persen", "2010-2020"),
                _column(2, "population_growth", "Laju pertumbuhan penduduk", "persen", "2020-2025"),
                _column(3, "population_growth", "Laju pertumbuhan penduduk", "persen", "2020-2026"),
            ],
        }],
        "note": "Periode adalah rentang antar-sensus/proyeksi, bukan nilai tahunan.",
    },
    {
        "source_id": "dda_2026",
        "table_key": "3_1_1_distribution",
        "table_no": "3.1.1",
        "title": "Distribusi Persentase Penduduk Menurut Kabupaten/Kota",
        "pages": [{
            "pdf_page": 179,
            "columns": [
                _column(1, "population_distribution", "Distribusi penduduk", "persen", "2020", 2020),
                _column(2, "population_distribution", "Distribusi penduduk", "persen", "2025", 2025),
                _column(3, "population_distribution", "Distribusi penduduk", "persen", "2026", 2026),
            ],
        }],
        "note": "",
    },
    {
        "source_id": "dda_2026",
        "table_key": "3_1_1_density",
        "table_no": "3.1.1",
        "title": "Kepadatan Penduduk Menurut Kabupaten/Kota",
        "pages": [{
            "pdf_page": 180,
            "columns": [
                _column(1, "population_density", "Kepadatan penduduk", "jiwa/km2", "2020", 2020),
                _column(2, "population_density", "Kepadatan penduduk", "jiwa/km2", "2025", 2025),
                _column(3, "population_density", "Kepadatan penduduk", "jiwa/km2", "2026", 2026),
            ],
        }],
        "note": "",
    },
    {
        "source_id": "dda_2026",
        "table_key": "3_1_1_sex_ratio",
        "table_no": "3.1.1",
        "title": "Rasio Jenis Kelamin Penduduk Menurut Kabupaten/Kota",
        "pages": [{
            "pdf_page": 181,
            "columns": [
                _column(1, "population_sex_ratio", "Rasio jenis kelamin", "laki-laki per 100 perempuan", "2020", 2020),
                _column(2, "population_sex_ratio", "Rasio jenis kelamin", "laki-laki per 100 perempuan", "2025", 2025),
                _column(3, "population_sex_ratio", "Rasio jenis kelamin", "laki-laki per 100 perempuan", "2026", 2026),
            ],
        }],
        "note": "",
    },
    {
        "source_id": "dda_2026",
        "table_key": "3_1_3_population_by_sex",
        "table_no": "3.1.3",
        "title": "Jumlah Penduduk Menurut Kabupaten/Kota dan Jenis Kelamin",
        "pages": [{
            "pdf_page": 183,
            "columns": [
                _column(1, "population_male", "Penduduk laki-laki", "orang", "2025", 2025),
                _column(2, "population_male", "Penduduk laki-laki", "orang", "2026", 2026),
                _column(3, "population_female", "Penduduk perempuan", "orang", "2025", 2025),
                _column(4, "population_female", "Penduduk perempuan", "orang", "2026", 2026),
                _column(5, "population_total", "Jumlah penduduk", "orang", "2025", 2025),
                _column(6, "population_total", "Jumlah penduduk", "orang", "2026", 2026),
            ],
        }],
        "note": "Proyeksi Penduduk Provinsi Jawa Barat 2020–2035.",
    },
    {
        "source_id": "dda_2026",
        "table_key": "3_2_16_unemployment_labor_force",
        "table_no": "3.2.16",
        "title": "Tingkat Pengangguran Terbuka (TPT) dan Tingkat Partisipasi Angkatan Kerja (TPAK)",
        "pages": [{
            "pdf_page": 218,
            "columns": [
                _column(1, "unemployment_rate", "Tingkat Pengangguran Terbuka (TPT)", "persen", "2024-Februari", 2024, "Februari"),
                _column(2, "unemployment_rate", "Tingkat Pengangguran Terbuka (TPT)", "persen", "2024-Agustus", 2024, "Agustus"),
                _column(3, "unemployment_rate", "Tingkat Pengangguran Terbuka (TPT)", "persen", "2025-Februari", 2025, "Februari"),
                _column(4, "unemployment_rate", "Tingkat Pengangguran Terbuka (TPT)", "persen", "2025-Agustus", 2025, "Agustus"),
                _column(6, "labor_force_participation_rate", "Tingkat Partisipasi Angkatan Kerja (TPAK)", "persen", "2024-Februari", 2024, "Februari"),
                _column(7, "labor_force_participation_rate", "Tingkat Partisipasi Angkatan Kerja (TPAK)", "persen", "2024-Agustus", 2024, "Agustus"),
                _column(8, "labor_force_participation_rate", "Tingkat Partisipasi Angkatan Kerja (TPAK)", "persen", "2025-Februari", 2025, "Februari"),
                _column(9, "labor_force_participation_rate", "Tingkat Partisipasi Angkatan Kerja (TPAK)", "persen", "2025-Agustus", 2025, "Agustus"),
            ],
        }],
        "note": (
            "Sumber Sakernas; pembobotan memakai proyeksi penduduk SP2020. "
            "Sel kabupaten/kota untuk Februari ditampilkan sebagai tidak tersedia."
        ),
    },
    {
        "source_id": "dda_2026",
        "table_key": "4_2_5_health_complaints",
        "table_no": "4.2.5",
        "title": "Persentase Penduduk yang Mempunyai Keluhan Kesehatan selama Sebulan Terakhir",
        "pages": [{
            "pdf_page": 311,
            "columns": [
                _column(i, "health_complaint_rate", "Penduduk dengan keluhan kesehatan selama sebulan terakhir", "persen", str(year), year)
                for i, year in enumerate(range(2021, 2026), start=1)
            ],
        }],
        "note": "Sumber Susenas.",
    },
    {
        "source_id": "dda_2026",
        "table_key": "4_2_11_health_insurance",
        "table_no": "4.2.11",
        "title": "Persentase Penduduk yang Memiliki Jaminan Kesehatan",
        "pages": [{
            "pdf_page": 322,
            "columns": [
                _column(1, "bpjs_health_insurance", "BPJS Kesehatan (PBI dan Non PBI)", "persen", "2024", 2024),
                _column(2, "bpjs_health_insurance", "BPJS Kesehatan (PBI dan Non PBI)", "persen", "2025", 2025),
                _column(3, "jamkesda", "Jaminan Kesehatan Daerah (Jamkesda)", "persen", "2024", 2024),
                _column(4, "jamkesda", "Jaminan Kesehatan Daerah (Jamkesda)", "persen", "2025", 2025),
            ],
        }],
        "note": "NA dan tanda kosong pada sumber dipertahankan sebagai tidak tersedia.",
    },
    {
        "source_id": "dda_2026",
        "table_key": "4_3_8_improved_sanitation",
        "table_no": "4.3.8",
        "title": (
            "Persentase Rumah Tangga yang Memiliki Akses Terhadap Sanitasi "
            "Layak Menurut Kabupaten/Kota di Provinsi Jawa Barat"
        ),
        "pages": [{
            "pdf_page": 343,
            "columns": [
                _column(
                    index,
                    "improved_sanitation_access",
                    "Rumah tangga dengan akses sanitasi layak",
                    "persen",
                    str(year),
                    year,
                )
                for index, year in enumerate(range(2020, 2026), start=1)
            ],
        }],
        "note": "Sumber Susenas; angka tahun 2020–2025 sesuai tabel 4.3.8.",
    },
    {
        "source_id": "dda_2026",
        "table_key": "4_3_9_improved_drinking_water",
        "table_no": "4.3.9",
        "title": (
            "Persentase Rumah Tangga yang Memiliki Akses Terhadap Sumber "
            "Air Minum Layak Menurut Kabupaten/Kota di Provinsi Jawa Barat"
        ),
        "pages": [{
            "pdf_page": 344,
            "columns": [
                _column(
                    index,
                    "improved_drinking_water_access",
                    "Rumah tangga dengan akses sumber air minum layak",
                    "persen",
                    str(year),
                    year,
                )
                for index, year in enumerate(range(2022, 2026), start=1)
            ],
        }],
        "note": "Sumber Susenas; angka tahun 2022–2025 sesuai tabel 4.3.9.",
    },
    {
        "source_id": "dda_2026",
        "table_key": "4_1_15_education_facilities",
        "table_no": "4.1.15",
        "title": (
            "Jumlah Desa/Kelurahan yang Memiliki Fasilitas Sekolah Menurut "
            "Kabupaten/Kota dan Tingkat Pendidikan di Provinsi Jawa Barat"
        ),
        "pages": [
            {
                "pdf_page": page,
                "columns": [
                    _column(
                        index,
                        indicator_id,
                        indicator_name,
                        "desa/kelurahan",
                        str(year),
                        year,
                    )
                    for index, year in enumerate((2021, 2024, 2025), start=1)
                ],
            }
            for page, indicator_id, indicator_name in [
                (275, "villages_with_primary_school", "Fasilitas SD"),
                (276, "villages_with_junior_high_school", "Fasilitas SMP"),
                (277, "villages_with_senior_high_school", "Fasilitas SMA"),
                (278, "villages_with_vocational_school", "Fasilitas SMK"),
                (279, "villages_with_university", "Fasilitas perguruan tinggi"),
            ]
        ],
        "note": (
            "Sumber BPS, Pendataan Potensi Desa (Podes). Desa mencakup UPT "
            "yang masih dibina kementerian terkait, sesuai catatan tabel."
        ),
    },
    {
        "source_id": "dda_2026",
        "table_key": "4_2_1_health_facilities",
        "table_no": "4.2.1",
        "title": (
            "Jumlah Desa/Kelurahan yang Memiliki Sarana Kesehatan Menurut "
            "Kabupaten/Kota di Provinsi Jawa Barat"
        ),
        "pages": [
            {
                "pdf_page": page,
                "columns": [
                    _column(
                        index,
                        indicator_id,
                        indicator_name,
                        "desa/kelurahan",
                        str(year),
                        year,
                    )
                    for index, year in enumerate((2021, 2024, 2025), start=1)
                ],
            }
            for page, indicator_id, indicator_name in [
                (293, "villages_with_hospital", "Fasilitas rumah sakit"),
                (294, "villages_with_maternity_hospital", "Fasilitas rumah sakit bersalin"),
                (295, "villages_with_polyclinic", "Fasilitas poliklinik"),
                (296, "villages_with_public_health_center", "Fasilitas puskesmas"),
                (297, "villages_with_auxiliary_health_center", "Fasilitas puskesmas pembantu"),
                (298, "villages_with_pharmacy", "Fasilitas apotek"),
                (299, "villages_with_principal_clinic", "Fasilitas klinik utama"),
            ]
        ],
        "note": (
            "Tanda kosong atau elipsis pada sumber dipertahankan sebagai tidak "
            "tersedia; halaman tabel tidak mencantumkan sumber data terpisah."
        ),
    },
    {
        "source_id": "dda_2026",
        "table_key": "4_6_1_provincial_poverty_series",
        "table_no": "4.6.1",
        "title": "Garis Kemiskinan, Jumlah dan Persentase Penduduk Miskin di Provinsi Jawa Barat",
        "pages": [{"pdf_page": 397}, {"pdf_page": 398}],
        "note": "Tabel provinsi menyajikan periode Maret dan September; September 2023 tidak dihitung.",
        "series": True,
    },
    {
        "source_id": "dda_2026",
        "table_key": "4_6_2_regional_poverty",
        "table_no": "4.6.2",
        "title": "Jumlah dan Persentase Penduduk Miskin Menurut Kabupaten/Kota",
        "pages": [{
            "pdf_page": 399,
            "columns": [
                _column(1, "poverty_line", "Garis kemiskinan", "rupiah/kapita/bulan", "2024", 2024),
                _column(2, "poverty_line", "Garis kemiskinan", "rupiah/kapita/bulan", "2025", 2025),
                _column(3, "poor_population_thousand", "Jumlah penduduk miskin", "ribu orang", "2024", 2024),
                _column(4, "poor_population_thousand", "Jumlah penduduk miskin", "ribu orang", "2025", 2025),
                _column(5, "poverty_rate", "Persentase penduduk miskin", "persen", "2024", 2024),
                _column(6, "poverty_rate", "Persentase penduduk miskin", "persen", "2025", 2025),
            ],
        }],
        "note": "Sumber Susenas; publikasi ini menampilkan tahun observasi, bukan bulan survei pada tabel.",
    },
    {
        "source_id": "dda_2026",
        "table_key": "4_6_5_human_development_index",
        "table_no": "4.6.5",
        "title": "Indeks Pembangunan Manusia Menurut Kabupaten/Kota",
        "pages": [{
            "pdf_page": 403,
            "columns": [
                _column(i, "human_development_index", "Indeks Pembangunan Manusia (IPM)", "poin", str(year), year)
                for i, year in enumerate(range(2022, 2026), start=1)
            ],
        }],
        "note": (
            "Catatan tabel menyatakan IPM 2020–2023 memakai UHH hasil Long Form "
            "SP2020; sumber seri Berita Resmi Statistik IPM."
        ),
    },
    {
        "source_id": "dda_2026",
        "table_key": "4_6_6_human_development_components",
        "table_no": "4.6.6",
        "title": "Komponen IPM Menurut Kabupaten/Kota",
        "pages": [
            {
                "pdf_page": 404,
                "columns": [
                    _column(1, "life_expectancy", "Umur Harapan Hidup", "tahun", "2024", 2024),
                    _column(2, "life_expectancy", "Umur Harapan Hidup", "tahun", "2025", 2025),
                    _column(3, "expected_years_schooling", "Harapan Lama Sekolah", "tahun", "2024", 2024),
                    _column(4, "expected_years_schooling", "Harapan Lama Sekolah", "tahun", "2025", 2025),
                    _column(5, "mean_years_schooling", "Rata-rata Lama Sekolah", "tahun", "2024", 2024),
                    _column(6, "mean_years_schooling", "Rata-rata Lama Sekolah", "tahun", "2025", 2025),
                ],
            },
            {
                "pdf_page": 405,
                "columns": [
                    _column(1, "adjusted_expenditure_per_capita", "Pengeluaran riil per kapita yang disesuaikan", "ribu rupiah/orang/tahun", "2024", 2024),
                    _column(2, "adjusted_expenditure_per_capita", "Pengeluaran riil per kapita yang disesuaikan", "ribu rupiah/orang/tahun", "2025", 2025),
                    _column(3, "hdi_growth", "Pertumbuhan IPM", "persen", "2024", 2024),
                    _column(4, "hdi_growth", "Pertumbuhan IPM", "persen", "2025", 2025),
                ],
            },
        ],
        "note": "",
    },
    {
        "source_id": "dda_2026",
        "table_key": "5_5_10_eggs_and_milk",
        "table_no": "5.5.10",
        "title": "Produksi Telur Unggas dan Susu Sapi Menurut Kabupaten/Kota",
        "pages": [
            {
                "pdf_page": 600,
                "columns": [
                    _column(1, "native_chicken_eggs", "Produksi telur ayam buras", "ton", "2024", 2024),
                    _column(2, "native_chicken_eggs", "Produksi telur ayam buras", "ton", "2025", 2025, note="angka sementara"),
                    _column(4, "layer_eggs", "Produksi telur ayam petelur", "ton", "2024", 2024),
                    _column(5, "layer_eggs", "Produksi telur ayam petelur", "ton", "2025", 2025, note="angka sementara"),
                ],
            },
            {
                "pdf_page": 601,
                "columns": [
                    _column(1, "duck_eggs", "Produksi telur itik", "ton", "2024", 2024),
                    _column(2, "duck_eggs", "Produksi telur itik", "ton", "2025", 2025, note="angka sementara"),
                    _column(4, "muscovy_duck_eggs", "Produksi telur itik manila", "ton", "2024", 2024),
                    _column(5, "muscovy_duck_eggs", "Produksi telur itik manila", "ton", "2025", 2025, note="angka sementara"),
                ],
            },
            {
                "pdf_page": 602,
                "columns": [
                    _column(1, "quail_eggs", "Produksi telur puyuh", "ton", "2024", 2024),
                    _column(2, "quail_eggs", "Produksi telur puyuh", "ton", "2025", 2025, note="angka sementara"),
                    _column(3, "dairy_cow_milk", "Produksi susu sapi perah", "ton", "2024", 2024),
                    _column(4, "dairy_cow_milk", "Produksi susu sapi perah", "ton", "2025", 2025, note="angka sementara"),
                    _column(5, "dairy_goat_milk", "Produksi susu kambing perah", "ton", "2024", 2024),
                    _column(6, "dairy_goat_milk", "Produksi susu kambing perah", "ton", "2025", 2025, note="angka sementara"),
                ],
            },
        ],
        "note": (
            "Nilai 2025 bertanda angka sementara. Sumber tabel: Dinas Ketahanan "
            "Pangan dan Peternakan Provinsi Jawa Barat."
        ),
    },
    {
        "source_id": "dda_2026",
        "table_key": "11_3_monthly_expenditure",
        "table_no": "11.3",
        "title": "Rata-rata Pengeluaran per Kapita Sebulan Makanan dan Bukan Makanan",
        "pages": [{
            "pdf_page": 801,
            "columns": [
                _column(1, "monthly_food_expenditure", "Pengeluaran makanan per kapita sebulan", "rupiah/orang/bulan", "2024", 2024),
                _column(2, "monthly_food_expenditure", "Pengeluaran makanan per kapita sebulan", "rupiah/orang/bulan", "2025", 2025),
                _column(3, "monthly_nonfood_expenditure", "Pengeluaran bukan makanan per kapita sebulan", "rupiah/orang/bulan", "2024", 2024),
                _column(4, "monthly_nonfood_expenditure", "Pengeluaran bukan makanan per kapita sebulan", "rupiah/orang/bulan", "2025", 2025),
                _column(5, "monthly_total_expenditure", "Jumlah pengeluaran per kapita sebulan", "rupiah/orang/bulan", "2024", 2024),
                _column(6, "monthly_total_expenditure", "Jumlah pengeluaran per kapita sebulan", "rupiah/orang/bulan", "2025", 2025),
            ],
        }],
        "note": "Sumber Susenas.",
    },
    {
        "source_id": "dda_2026",
        "table_key": "11_4_expenditure_shares",
        "table_no": "11.4",
        "title": "Persentase Pengeluaran per Kapita Sebulan Makanan dan Bukan Makanan",
        "pages": [{
            "pdf_page": 802,
            "columns": [
                _column(1, "food_expenditure_share", "Persentase pengeluaran makanan", "persen", "2024", 2024),
                _column(2, "food_expenditure_share", "Persentase pengeluaran makanan", "persen", "2025", 2025),
                _column(3, "nonfood_expenditure_share", "Persentase pengeluaran bukan makanan", "persen", "2024", 2024),
                _column(4, "nonfood_expenditure_share", "Persentase pengeluaran bukan makanan", "persen", "2025", 2025),
            ],
        }],
        "note": "Sumber Susenas.",
    },
    {
        "source_id": "dda_2026",
        "table_key": "13_2_5_grdp_per_capita_current",
        "table_no": "13.2.5",
        "title": "PDRB per Kapita Atas Dasar Harga Berlaku Menurut Kabupaten/Kota",
        "pages": [{
            "pdf_page": 885,
            "columns": [
                _column(i, "grdp_per_capita_current", "PDRB per kapita atas dasar harga berlaku", "ribu rupiah", str(year), year,
                       note="angka sementara" if year == 2024 else "angka sangat sementara" if year == 2025 else "")
                for i, year in enumerate(range(2021, 2026), start=1)
            ],
        }],
        "note": "Tahun 2024 bertanda angka sementara; tahun 2025 bertanda angka sangat sementara.",
    },
    {
        "source_id": "dda_2026",
        "table_key": "13_2_6_grdp_per_capita_constant",
        "table_no": "13.2.6",
        "title": "PDRB per Kapita Atas Dasar Harga Konstan 2010 Menurut Kabupaten/Kota",
        "pages": [{
            "pdf_page": 886,
            "columns": [
                _column(i, "grdp_per_capita_constant_2010", "PDRB per kapita atas dasar harga konstan 2010", "ribu rupiah", str(year), year,
                       note="angka sementara" if year == 2024 else "angka sangat sementara" if year == 2025 else "")
                for i, year in enumerate(range(2021, 2026), start=1)
            ],
        }],
        "note": "Tahun 2024 bertanda angka sementara; tahun 2025 bertanda angka sangat sementara.",
    },
    {
        "source_id": "dda_2026",
        "table_key": "13_2_7_grdp_per_capita_growth",
        "table_no": "13.2.7",
        "title": "Laju Pertumbuhan PDRB per Kapita Atas Dasar Harga Konstan 2010",
        "pages": [{
            "pdf_page": 887,
            "columns": [
                _column(i, "grdp_per_capita_growth", "Laju pertumbuhan PDRB per kapita", "persen", str(year), year,
                       note="angka sementara" if year == 2024 else "angka sangat sementara" if year == 2025 else "")
                for i, year in enumerate(range(2021, 2026), start=1)
            ],
        }],
        "note": "Tahun 2024 bertanda angka sementara; tahun 2025 bertanda angka sangat sementara.",
    },
    {
        "source_id": "statda_2026",
        "table_key": "appendix_4_population_sex_ratio",
        "table_no": "Lampiran 4",
        "title": "Rasio Jenis Kelamin Penduduk Kabupaten/Kota di Jawa Barat",
        "pages": [{
            "pdf_page": 70,
            "columns": [
                _column(i, "population_sex_ratio", "Rasio jenis kelamin", "laki-laki per 100 perempuan", str(year), year)
                for i, year in enumerate(range(2024, 2027), start=1)
            ],
        }],
        "note": "Lampiran Statistik Daerah; sumber yang dicantumkan adalah Jawa Barat Dalam Angka 2026.",
    },
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _clean_cell(value: Any) -> str:
    if value is None:
        return ""
    return unicodedata.normalize("NFKC", str(value)).strip()


def _parse_indonesian_number(raw_value: Any) -> tuple[float | None, str]:
    raw = _clean_cell(raw_value)
    compact = re.sub(r"\s+", "", raw)
    if not compact or compact.upper() == "NA" or compact in {"-", "–", "—", "...", "…", "�"}:
        return None, "missing_in_source"

    token = re.sub(r"\.{2,}", ".", re.sub(r"[^0-9,.\-]", "", compact))
    token = token.strip(".,")
    if not token or token in {"-", ".", ",", "-.", "-,"}:
        return None, "missing_in_source"

    if "," in token:
        if token.count(",") != 1:
            return None, "unparsed_source_value"
        integer_part, decimal_part = token.split(",", 1)
        integer_part = integer_part.replace(".", "")
        normalized = f"{integer_part}.{decimal_part}"
        try:
            return float(normalized), "numeric"
        except ValueError:
            return None, "unparsed_source_value"

    if re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+", token):
        return float(token.replace(".", "")), "numeric"
    if re.fullmatch(r"-?\d+", token):
        return float(token), "numeric"
    if re.fullmatch(r"-?\d+\.\d+", token):
        return float(token), "source_decimal_dot"
    return None, "unparsed_source_value"


def _extract_one_table(pdf: pdfplumber.PDF, page_number: int) -> list[list[Any]]:
    if page_number < 1 or page_number > len(pdf.pages):
        raise ValueError(f"Nomor halaman PDF di luar cakupan: {page_number}")
    tables = pdf.pages[page_number - 1].extract_tables()
    if len(tables) != 1:
        raise ValueError(
            f"Halaman PDF {page_number}: diharapkan satu tabel, ditemukan {len(tables)}."
        )
    return tables[0]


def _raw_rows(table: list[list[Any]], page_number: int, table_key: str) -> list[dict[str, Any]]:
    width = max((len(row) for row in table), default=0)
    result = []
    for row_index, row in enumerate(table, start=1):
        record: dict[str, Any] = {
            "table_key": table_key,
            "pdf_page": page_number,
            "source_row": row_index,
        }
        for column_index in range(width):
            record[f"cell_{column_index}"] = _clean_cell(
                row[column_index] if column_index < len(row) else ""
            )
        result.append(record)
    return result


def _region_rows(table: list[list[Any]]) -> list[tuple[int, str, str, str]]:
    expected_index = 0
    result: list[tuple[int, str, str, str]] = []
    for row_index, row in enumerate(table):
        label = _clean_cell(row[0] if row else "")
        label = re.sub(r"\s+", " ", label).strip()
        if not label:
            continue
        folded = label.casefold()
        if (
            "kabupaten/" in folded
            or "kota/" in folded
            or re.fullmatch(r"\(\d+\)", label)
        ):
            continue
        if label == "Jawa Barat":
            result.append((row_index, "Jawa Barat", "Jawa Barat", "provinsi"))
            continue
        if expected_index >= len(REGION_ORDER):
            continue

        source_label, canonical_name, region_type = REGION_ORDER[expected_index]
        acceptable = {source_label, canonical_name}
        label_matches_expected = label in acceptable
        if not label_matches_expected:
            for candidate in acceptable:
                if label.endswith(candidate):
                    prefix = label[:-len(candidate)]
                    stray_letters = re.sub(r"[^A-Za-z]", "", prefix)
                    if prefix.strip() and len(stray_letters) <= 3:
                        label_matches_expected = True
                        break
        if not label_matches_expected:
            raise ValueError(
                f"Urutan/nama wilayah tabel tidak sesuai pada baris {row_index + 1}: "
                f"ditemukan {label!r}, diharapkan salah satu dari {sorted(acceptable)!r}."
            )
        result.append((row_index, label, canonical_name, region_type))
        expected_index += 1

    if expected_index != len(REGION_ORDER):
        raise ValueError(
            f"Cakupan wilayah tabel tidak lengkap: {expected_index}/27."
        )
    return result


def _record_value(
    *,
    source_id: str,
    table_key: str,
    table_no: str,
    table_title: str,
    page_number: int,
    region_name: str,
    region_type: str,
    column: dict[str, Any],
    raw_value: Any,
) -> dict[str, Any]:
    value, value_status = _parse_indonesian_number(raw_value)
    source = PUBLICATIONS[source_id]
    year_value = column["year"]
    return {
        "source_id": source_id,
        "table_key": table_key,
        "table_no": table_no,
        "table_title": table_title,
        "indicator_id": column["indicator_id"],
        "indicator_name": column["indicator_name"],
        "region_name": region_name,
        "region_type": region_type,
        "year": "" if year_value is None else year_value,
        "reference_period": column["reference_period"],
        "observation_period": column["period"],
        "value": "" if value is None else value,
        "unit": column["unit"],
        "source_value": _clean_cell(raw_value),
        "value_status": value_status,
        "source_note": column.get("note", ""),
        "source_pdf": source["file_name"],
        "source_pdf_page": page_number,
        "printed_page": page_number - source["printed_page_offset"],
    }


def _extract_geo_table(
    pdfs: dict[str, pdfplumber.PDF],
    spec: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    records: list[dict[str, Any]] = []
    raw_rows: list[dict[str, Any]] = []
    for page_spec in spec["pages"]:
        page_number = page_spec["pdf_page"]
        table = _extract_one_table(pdfs[spec["source_id"]], page_number)
        raw_rows.extend(_raw_rows(table, page_number, spec["table_key"]))
        for row_index, _label, region_name, region_type in _region_rows(table):
            row = table[row_index]
            for column in page_spec["columns"]:
                raw_value = row[column["index"]] if column["index"] < len(row) else ""
                records.append(_record_value(
                    source_id=spec["source_id"],
                    table_key=spec["table_key"],
                    table_no=spec["table_no"],
                    table_title=spec["title"],
                    page_number=page_number,
                    region_name=region_name,
                    region_type=region_type,
                    column=column,
                    raw_value=raw_value,
                ))
    return records, raw_rows


def _extract_provincial_poverty(
    pdfs: dict[str, pdfplumber.PDF],
    spec: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    page_indicators = {
        397: [
            (2, "poverty_line_urban", "Garis kemiskinan perkotaan", "rupiah/kapita/bulan"),
            (3, "poverty_line_rural", "Garis kemiskinan perdesaan", "rupiah/kapita/bulan"),
            (4, "poor_population_urban", "Penduduk miskin perkotaan", "ribu orang"),
            (5, "poor_population_rural", "Penduduk miskin perdesaan", "ribu orang"),
            (6, "poor_population_total", "Penduduk miskin perkotaan dan perdesaan", "ribu orang"),
        ],
        398: [
            (2, "poverty_rate_urban", "Persentase penduduk miskin perkotaan", "persen"),
            (3, "poverty_rate_rural", "Persentase penduduk miskin perdesaan", "persen"),
            (4, "poverty_rate", "Persentase penduduk miskin perkotaan dan perdesaan", "persen"),
        ],
    }
    records: list[dict[str, Any]] = []
    raw_rows: list[dict[str, Any]] = []
    for page_number, indicators in page_indicators.items():
        table = _extract_one_table(pdfs[spec["source_id"]], page_number)
        raw_rows.extend(_raw_rows(table, page_number, spec["table_key"]))
        for row_index, row in enumerate(table):
            if len(row) < 2:
                continue
            year_text = _clean_cell(row[0])
            if not re.fullmatch(r"20\d{2}", year_text):
                continue
            year = int(year_text)
            month_text = re.sub(r"\s+", " ", _clean_cell(row[1])).strip()
            month_match = re.search(r"Maret|March|September", month_text, re.IGNORECASE)
            if not month_match:
                continue
            month = "Maret" if month_match.group(0).casefold() in {"maret", "march"} else "September"
            period = f"{year}-{month}"
            for column_index, indicator_id, indicator_name, unit in indicators:
                raw_value = row[column_index] if column_index < len(row) else ""
                records.append(_record_value(
                    source_id=spec["source_id"],
                    table_key=spec["table_key"],
                    table_no=spec["table_no"],
                    table_title=spec["title"],
                    page_number=page_number,
                    region_name="Jawa Barat",
                    region_type="provinsi",
                    column={
                        "indicator_id": indicator_id,
                        "indicator_name": indicator_name,
                        "unit": unit,
                        "period": period,
                        "year": year,
                        "reference_period": month,
                        "note": "",
                    },
                    raw_value=raw_value,
                ))
    return records, raw_rows


def _raw_output_path(table_key: str) -> Path:
    return RAW_OUTPUT_DIR / f"table-{table_key}.csv"


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows and path != OVERLAP_AUDIT_PATH:
        raise ValueError(f"Tidak ada baris untuk ditulis ke {path}.")
    fieldnames = (
        list(dict.fromkeys(key for row in rows for key in row))
        if rows
        else [
            "indicator_id", "indicator_name", "region_name", "observation_period",
            "unit", "left_table_key", "left_table_no", "left_source_id",
            "left_value", "left_source_value", "left_status", "left_pdf_page",
            "right_table_key", "right_table_no", "right_source_id", "right_value",
            "right_source_value", "right_status", "right_pdf_page",
            "comparison_status", "note",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _table_validation(records: list[dict[str, Any]]) -> dict[str, Any]:
    regional_names = {
        row["region_name"] for row in records
        if row["region_type"] in {"kabupaten", "kota"}
    }
    missing_count = sum(row["value_status"] == "missing_in_source" for row in records)
    cross_table_conflicts = sum(
        row["value_status"] == "cross_table_conflict" for row in records
    )
    parse_errors = [
        {
            "region_name": row["region_name"],
            "indicator_id": row["indicator_id"],
            "observation_period": row["observation_period"],
            "source_value": row["source_value"],
            "page": row["source_pdf_page"],
        }
        for row in records
        if row["value_status"] == "unparsed_source_value"
    ]
    review_values = sum(row["value_status"] == "source_decimal_dot" for row in records)
    keys = [
        (
            row["indicator_id"],
            row["region_name"],
            row["observation_period"],
        )
        for row in records
    ]
    duplicates = len(keys) - len(set(keys))
    return {
        "regional_coverage": len(regional_names),
        "regions": sorted(regional_names),
        "observation_rows": len(records),
        "source_missing_values": missing_count,
        "unparsed_values": parse_errors,
        "source_decimal_dot_values": review_values,
        "cross_table_conflicts": cross_table_conflicts,
        "duplicate_observations": duplicates,
    }


def _manual_comparison(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    import pandas as pd

    manual = pd.read_csv(MANUAL_DATA_PATH)
    manual["kab_kota"] = manual["kab_kota"].astype(str).str.strip()
    comparisons: list[dict[str, Any]] = []
    source_mapping = {
        "human_development_index": ("ipm", "poin"),
        "grdp_per_capita_current": ("pdrb", "ribu rupiah"),
        "poverty_rate": ("kemiskinan", "persen"),
        "population_total": ("penduduk", "orang"),
    }
    for row in records:
        indicator_id = row["indicator_id"]
        if indicator_id not in source_mapping or row["region_type"] not in {"kabupaten", "kota"}:
            continue
        if row["value_status"] not in {"numeric", "source_decimal_dot"} or not row["year"]:
            continue
        manual_column, manual_unit = source_mapping[indicator_id]
        year = int(row["year"])
        manual_rows = manual[
            (manual["kab_kota"] == row["region_name"])
            & (manual["tahun"] == year)
        ]
        if manual_rows.empty:
            continue
        manual_value = float(manual_rows.iloc[0][manual_column])
        bps_value = float(row["value"])
        comparisons.append({
            "indicator_id": indicator_id,
            "indicator_name": row["indicator_name"],
            "region_name": row["region_name"],
            "year": year,
            "manual_value": manual_value,
            "bps_value": bps_value,
            "manual_unit": manual_unit,
            "bps_unit": row["unit"],
            "difference_bps_minus_manual": bps_value - manual_value,
            "comparison_status": "same" if bps_value == manual_value else "different",
            "table_no": row["table_no"],
            "source_pdf_page": row["source_pdf_page"],
            "note": (
                "Perbandingan nilai saja; metadata sumber/definisi dataset manual "
                "belum terverifikasi."
            ),
        })
    return comparisons


def _cross_table_overlap_audit(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str, str, str], list[dict[str, Any]]] = {}
    for row in records:
        if row["region_type"] not in {"kabupaten", "kota", "provinsi"}:
            continue
        key = (
            row["indicator_id"],
            row["region_name"],
            row["observation_period"],
            row["unit"],
        )
        grouped.setdefault(key, []).append(row)

    audit_rows: list[dict[str, Any]] = []
    for (indicator_id, region_name, period, unit), group in grouped.items():
        distinct_tables = {row["table_key"] for row in group}
        if len(distinct_tables) < 2:
            continue
        for left, right in itertools.combinations(group, 2):
            if left["table_key"] == right["table_key"]:
                continue
            left_numeric = left["value_status"] == "numeric"
            right_numeric = right["value_status"] == "numeric"
            if left_numeric and right_numeric:
                status = (
                    "same"
                    if float(left["value"]) == float(right["value"])
                    else "different"
                )
            elif (
                left["value_status"] == "missing_in_source"
                and right["value_status"] == "missing_in_source"
            ):
                status = "both_missing"
            else:
                status = "needs_review"
            audit_rows.append({
                "indicator_id": indicator_id,
                "indicator_name": left["indicator_name"],
                "region_name": region_name,
                "observation_period": period,
                "unit": unit,
                "left_table_key": left["table_key"],
                "left_table_no": left["table_no"],
                "left_source_id": left["source_id"],
                "left_value": left["value"],
                "left_source_value": left["source_value"],
                "left_status": left["value_status"],
                "left_pdf_page": left["source_pdf_page"],
                "right_table_key": right["table_key"],
                "right_table_no": right["table_no"],
                "right_source_id": right["source_id"],
                "right_value": right["value"],
                "right_source_value": right["source_value"],
                "right_status": right["value_status"],
                "right_pdf_page": right["source_pdf_page"],
                "comparison_status": status,
                "note": (
                    "Nilai dari tabel/publikasi berbeda dipertahankan terpisah; "
                    "tidak ada nilai yang dipilih atau ditimpa."
                ),
            })
    return audit_rows


def extract_publications(write_outputs: bool = True) -> dict[str, Any]:
    pdf_paths = {
        source_id: RAW_PDF_DIR / metadata["file_name"]
        for source_id, metadata in PUBLICATIONS.items()
    }
    for source_id, path in pdf_paths.items():
        if not path.is_file():
            raise FileNotFoundError(f"PDF sumber tidak ditemukan: {path}")
        actual_hash = _sha256(path)
        expected_hash = PUBLICATIONS[source_id]["sha256"]
        if actual_hash != expected_hash:
            raise ValueError(
                f"Hash PDF {PUBLICATIONS[source_id]['title']} tidak cocok. "
                "Ekstraksi dibatalkan."
            )

    with (
        pdfplumber.open(pdf_paths["dda_2026"]) as dda_pdf,
        pdfplumber.open(pdf_paths["statda_2026"]) as statda_pdf,
    ):
        pdfs = {"dda_2026": dda_pdf, "statda_2026": statda_pdf}
        observations: list[dict[str, Any]] = []
        raw_output: dict[str, list[dict[str, Any]]] = {}
        table_errors: list[dict[str, Any]] = []

        for spec in TABLE_SPECS:
            try:
                if spec.get("series"):
                    extracted, raw_rows = _extract_provincial_poverty(pdfs, spec)
                else:
                    extracted, raw_rows = _extract_geo_table(pdfs, spec)
                observations.extend(extracted)
                raw_output[spec["table_key"]] = raw_rows
            except (IndexError, ValueError) as error:
                table_errors.append({
                    "table_key": spec["table_key"],
                    "table_no": spec["table_no"],
                    "error": str(error),
                })

    duplicate_keys = [
        (row["table_key"], row["indicator_id"], row["region_name"], row["observation_period"])
        for row in observations
    ]
    duplicate_observations = len(duplicate_keys) - len(set(duplicate_keys))
    unparsed_values = [
        row for row in observations
        if row["value_status"] == "unparsed_source_value"
    ]
    table_summaries = []
    for spec in TABLE_SPECS:
        subset = [row for row in observations if row["table_key"] == spec["table_key"]]
        validation = _table_validation(subset) if subset else {
            "regional_coverage": 0,
            "regions": [],
            "observation_rows": 0,
            "source_missing_values": 0,
            "unparsed_values": [],
            "source_decimal_dot_values": 0,
            "cross_table_conflicts": 0,
            "duplicate_observations": 0,
        }
        table_summaries.append({
            "table_key": spec["table_key"],
            "table_no": spec["table_no"],
            "title": spec["title"],
            "source_id": spec["source_id"],
            "pages": [page["pdf_page"] for page in spec["pages"]],
            "note": spec["note"],
            **validation,
        })

    cross_table_overlaps = _cross_table_overlap_audit(observations)
    overlap_counts = Counter(
        row["comparison_status"] for row in cross_table_overlaps
    )
    conflicted_keys = {
        (
            row[f"{side}_table_key"],
            row["indicator_id"],
            row["region_name"],
            row["observation_period"],
        )
        for row in cross_table_overlaps
        if row["comparison_status"] in {"different", "needs_review"}
        for side in ("left", "right")
    }
    for row in observations:
        key = (
            row["table_key"],
            row["indicator_id"],
            row["region_name"],
            row["observation_period"],
        )
        if (
            key in conflicted_keys
            and row["value_status"] in {"numeric", "source_decimal_dot"}
        ):
            row["value_status"] = "cross_table_conflict"
    comparison = _manual_comparison(observations)
    comparison_counts = Counter(row["comparison_status"] for row in comparison)
    indicator_summaries: dict[str, dict[str, Any]] = {}
    for row in observations:
        indicator_key = f"{row['table_key']}:{row['indicator_id']}"
        summary = indicator_summaries.setdefault(indicator_key, {
            "indicator_name": row["indicator_name"],
            "unit": row["unit"],
            "table_key": row["table_key"],
            "table_numbers": set(),
            "regions": set(),
            "observation_periods": set(),
            "years": set(),
            "numeric_observations": 0,
            "source_missing_values": 0,
            "cross_table_conflicts": 0,
        })
        summary["table_numbers"].add(row["table_no"])
        summary["regions"].add(row["region_name"])
        summary["observation_periods"].add(row["observation_period"])
        if row["year"] != "":
            summary["years"].add(int(row["year"]))
        if row["value_status"] in {"numeric", "source_decimal_dot"}:
            summary["numeric_observations"] += 1
        elif row["value_status"] == "missing_in_source":
            summary["source_missing_values"] += 1
        elif row["value_status"] == "cross_table_conflict":
            summary["cross_table_conflicts"] += 1

    for summary in indicator_summaries.values():
        summary["table_numbers"] = sorted(summary["table_numbers"])
        summary["regions"] = sorted(summary["regions"])
        summary["observation_periods"] = sorted(summary["observation_periods"])
        summary["years"] = sorted(summary["years"])
        summary["regional_coverage"] = len(
            set(summary["regions"]) & {region[1] for region in REGION_ORDER}
        )
        summary["earliest_year"] = min(summary["years"]) if summary["years"] else None
        summary["latest_year"] = max(summary["years"]) if summary["years"] else None

    errors = list(table_errors)
    if duplicate_observations:
        errors.append({
            "error": f"Ditemukan {duplicate_observations} observasi duplikat."
        })
    if unparsed_values:
        errors.append({
            "error": f"Ditemukan {len(unparsed_values)} nilai sumber yang tidak dapat diurai."
        })
    source_decimal_dot_rows = [
        {
            "table_key": row["table_key"],
            "table_no": row["table_no"],
            "indicator_id": row["indicator_id"],
            "region_name": row["region_name"],
            "observation_period": row["observation_period"],
            "source_value": row["source_value"],
            "source_pdf_page": row["source_pdf_page"],
            "note": (
                "Nilai disimpan sesuai angka berciri desimal titik pada PDF, "
                "tetapi tidak digunakan pada tampilan numerik dashboard sampai ditinjau."
            ),
        }
        for row in observations
        if row["value_status"] == "source_decimal_dot"
    ]
    validation = {
        "status": (
            "needs_review" if errors
            else "passed_with_warnings"
            if source_decimal_dot_rows or overlap_counts.get("different", 0)
            or overlap_counts.get("needs_review", 0)
            else "passed"
        ),
        "errors": errors,
        "warnings": source_decimal_dot_rows,
        "duplicate_observations": duplicate_observations,
        "unparsed_values": len(unparsed_values),
        "source_missing_values": sum(
            row["value_status"] == "missing_in_source" for row in observations
        ),
        "source_decimal_dot_values": sum(
            row["value_status"] == "source_decimal_dot" for row in observations
        ),
        "region_count_expected": 27,
        "manual_comparison": {
            "matched_pairs": len(comparison),
            "same": comparison_counts.get("same", 0),
            "different": comparison_counts.get("different", 0),
        },
        "cross_table_overlaps": {
            "pairs": len(cross_table_overlaps),
            "same": overlap_counts.get("same", 0),
            "different": overlap_counts.get("different", 0),
            "both_missing": overlap_counts.get("both_missing", 0),
            "needs_review": overlap_counts.get("needs_review", 0),
        },
        "tables": table_summaries,
    }
    extracted_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    manifest = {
        "dataset_id": "bps_jawa_barat_2026_publication_extract",
        "created_at_utc": extracted_at,
        "extraction_method": (
            "Ekstraksi tabel lokal dari PDF publikasi resmi; tidak menggunakan "
            "WebAPI, interpolasi, atau ekstrapolasi."
        ),
        "publications": {
            source_id: {
                **metadata,
                "local_file": str(Path("data") / "raw" / "bps_publications" / metadata["file_name"]),
                "actual_sha256": _sha256(pdf_paths[source_id]),
            }
            for source_id, metadata in PUBLICATIONS.items()
        },
        "observations_file": str(OBSERVATIONS_PATH.relative_to(ROOT)),
        "manual_comparison_file": str(COMPARISON_PATH.relative_to(ROOT)),
        "cross_table_overlap_audit_file": str(OVERLAP_AUDIT_PATH.relative_to(ROOT)),
        "raw_extracted_directory": str(RAW_OUTPUT_DIR.relative_to(ROOT)),
        "indicators": indicator_summaries,
        "validation": validation,
        "active_dashboard_status": (
            "Dashboard utama memakai empat seri prioritas BPS 2026 yang lulus validasi; "
            "seri tematik ditawarkan hanya pada periode dengan 27 nilai numerik. "
            "Dataset manual tetap diarsipkan dan digunakan halaman analisis lama."
        ),
        "manual_dataset_archive_file": str(MANUAL_DATA_PATH.relative_to(ROOT)),
        "manual_dataset_sha256": _sha256(MANUAL_DATA_PATH),
    }

    if write_outputs:
        for table_key, rows in raw_output.items():
            _write_csv(_raw_output_path(table_key), rows)
        _write_csv(OBSERVATIONS_PATH, observations)
        _write_csv(OVERLAP_AUDIT_PATH, cross_table_overlaps)
        if not comparison:
            raise ValueError(
                "Tidak ada pasangan pembanding BPS-manual; hasil perbandingan tidak ditulis."
            )
        _write_csv(COMPARISON_PATH, comparison)
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        VALIDATION_PATH.write_text(
            json.dumps(validation, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        manifest["observations_sha256"] = _sha256(OBSERVATIONS_PATH)
        manifest["manual_comparison_sha256"] = _sha256(COMPARISON_PATH)
        manifest["cross_table_overlap_audit_sha256"] = _sha256(OVERLAP_AUDIT_PATH)
        manifest["raw_extracted_files"] = {
            str(path.relative_to(ROOT)): {
                "sha256": _sha256(path),
                "rows": len(raw_output[table_key]),
            }
            for table_key in raw_output
            for path in [_raw_output_path(table_key)]
        }
        MANIFEST_PATH.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return {
        "observations": observations,
        "comparison": comparison,
        "cross_table_overlaps": cross_table_overlaps,
        "manifest": manifest,
        "validation": validation,
    }


def main() -> int:
    result = extract_publications()
    validation = result["validation"]
    print(f"Status validasi: {validation['status']}")
    print(f"Tabel logical: {len({item['table_no'] + ':' + item['source_id'] for item in TABLE_SPECS})}")
    print(f"Observasi tersimpan: {len(result['observations'])}")
    print(f"Perbandingan manual: {validation['manual_comparison']}")
    print(f"Nilai kosong yang tercantum di sumber: {validation['source_missing_values']}")
    print(f"Nilai gagal diurai: {validation['unparsed_values']}")
    if validation["errors"]:
        for error in validation["errors"]:
            print(f"ERROR: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
