import html
import hashlib
import json
import os
import base64
import copy
import textwrap
from datetime import datetime

import pandas as pd
import numpy as np
import folium
import branca.colormap
import plotly.io as pio
import plotly.graph_objects as go
import streamlit as st
from branca.element import Element, MacroElement
from jinja2 import Template
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import pdist, squareform
from scipy.stats import linregress, pearsonr
from shapely.geometry import mapping, shape
from streamlit_folium import st_folium

from analysis_utils import (
    check_panel_completeness,
    check_unit_consistency,
    compare_region_names,
    fit_linear_regression,
    prepare_data,
)

st.set_page_config(
    page_title="Potret Jawa Barat | Dashboard Wilayah",
    layout="wide",
    initial_sidebar_state="collapsed",
)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOGO_PATH = os.path.join(BASE_DIR, "Logo.webp")
GEOJSON_PATH = os.path.join(BASE_DIR, "Provinsi Jawa Barat-KAB_KOTA.geojson")
DATA_PATH = os.path.join(BASE_DIR, "data", "processed", "jabar_2021_2025.csv")
RAW_DATA_PATH = os.path.join(BASE_DIR, "data", "raw", "jabar_2021_2025.csv")
LEGACY_DATA_PATH = os.path.join(BASE_DIR, "data", "jabar_2021_2025.csv")
PROVENANCE_PATH = os.path.join(BASE_DIR, "data", "provenance.json")
BPS_DATA_PATH = os.path.join(BASE_DIR, "data", "processed", "bps_2026", "observations.csv")
BPS_COMPARISON_PATH = os.path.join(BASE_DIR, "data", "processed", "bps_2026", "manual_comparison.csv")
BPS_OVERLAP_AUDIT_PATH = os.path.join(
    BASE_DIR, "data", "processed", "bps_2026", "cross_table_overlap_audit.csv"
)
BPS_PROVENANCE_PATH = os.path.join(BASE_DIR, "data", "provenance_bps_2026.json")
VALIDATION_LOG_PATH = os.path.join(BASE_DIR, "data", "validation", "jabar_2021_2025_validation.json")
IMAGE_DIR = os.path.join(BASE_DIR, "assets", "images")
BPS_DASHBOARD_SERIES = [
    {
        "label": "PDRB per Kapita",
        "table_key": "13_2_5_grdp_per_capita_current",
        "indicator_id": "grdp_per_capita_current",
        "unit": "ribu rupiah",
        "precision": 0,
        "expected_periods": ["2021", "2022", "2023", "2024", "2025"],
        "expected_manual_matches": 135,
        "map_title": "PDRB per Kapita (ribu rupiah)",
        "priority": True,
    },
    {
        "label": "IPM",
        "table_key": "4_6_5_human_development_index",
        "indicator_id": "human_development_index",
        "unit": "poin",
        "precision": 2,
        "expected_periods": ["2022", "2023", "2024", "2025"],
        "expected_manual_matches": 108,
        "map_title": "IPM (poin)",
        "priority": True,
    },
    {
        "label": "Kemiskinan",
        "table_key": "4_6_2_regional_poverty",
        "indicator_id": "poverty_rate",
        "unit": "persen",
        "precision": 2,
        "expected_periods": ["2024", "2025"],
        "expected_manual_matches": 54,
        "map_title": "Penduduk miskin (persen)",
        "priority": True,
    },
    {
        "label": "Jumlah penduduk",
        "table_key": "3_1_3_population_by_sex",
        "indicator_id": "population_total",
        "unit": "orang",
        "precision": 0,
        "expected_periods": ["2025"],
        "expected_manual_matches": 27,
        "map_title": "Jumlah penduduk (orang)",
        "priority": True,
    },
    {
        "label": "TPT",
        "table_key": "3_2_16_unemployment_labor_force",
        "indicator_id": "unemployment_rate",
        "unit": "persen",
        "precision": 2,
        "allowed_periods": ["2024-Agustus", "2025-Agustus"],
        "map_title": "Tingkat Pengangguran Terbuka (persen)",
    },
    {
        "label": "TPAK",
        "table_key": "3_2_16_unemployment_labor_force",
        "indicator_id": "labor_force_participation_rate",
        "unit": "persen",
        "precision": 2,
        "allowed_periods": ["2024-Agustus", "2025-Agustus"],
        "map_title": "Tingkat Partisipasi Angkatan Kerja (persen)",
    },
    {
        "label": "Keluhan kesehatan",
        "table_key": "4_2_5_health_complaints",
        "indicator_id": "health_complaint_rate",
        "unit": "persen",
        "precision": 2,
        "map_title": "Penduduk dengan keluhan kesehatan (persen)",
    },
    {
        "label": "Sanitasi layak",
        "table_key": "4_3_8_improved_sanitation",
        "indicator_id": "improved_sanitation_access",
        "unit": "persen",
        "precision": 2,
        "map_title": "Rumah tangga dengan sanitasi layak (persen)",
    },
    {
        "label": "Air minum layak",
        "table_key": "4_3_9_improved_drinking_water",
        "indicator_id": "improved_drinking_water_access",
        "unit": "persen",
        "precision": 2,
        "map_title": "Rumah tangga dengan air minum layak (persen)",
    },
    {
        "label": "Fasilitas SD",
        "table_key": "4_1_15_education_facilities",
        "indicator_id": "villages_with_primary_school",
        "unit": "desa/kelurahan",
        "precision": 0,
        "map_title": "Desa/kelurahan dengan fasilitas SD",
    },
    {
        "label": "Fasilitas SMP",
        "table_key": "4_1_15_education_facilities",
        "indicator_id": "villages_with_junior_high_school",
        "unit": "desa/kelurahan",
        "precision": 0,
        "map_title": "Desa/kelurahan dengan fasilitas SMP",
    },
    {
        "label": "Fasilitas SMA",
        "table_key": "4_1_15_education_facilities",
        "indicator_id": "villages_with_senior_high_school",
        "unit": "desa/kelurahan",
        "precision": 0,
        "map_title": "Desa/kelurahan dengan fasilitas SMA",
    },
    {
        "label": "Fasilitas SMK",
        "table_key": "4_1_15_education_facilities",
        "indicator_id": "villages_with_vocational_school",
        "unit": "desa/kelurahan",
        "precision": 0,
        "map_title": "Desa/kelurahan dengan fasilitas SMK",
    },
    {
        "label": "Fasilitas perguruan tinggi",
        "table_key": "4_1_15_education_facilities",
        "indicator_id": "villages_with_university",
        "unit": "desa/kelurahan",
        "precision": 0,
        "map_title": "Desa/kelurahan dengan fasilitas perguruan tinggi",
    },
]
LANDMARKS = {
    "gedung_sate": {
        "name": "Gedung Sate",
        "location": "Bandung, Jawa Barat",
        "filename": "gedung-sate.webp",
        "photographer": "Gunawan Kartapranata",
        "source": "https://commons.wikimedia.org/wiki/File:Gedung_Sate_Bandung.jpg",
        "license": "CC BY-SA 3.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/3.0/",
    },
    "monumen_perjuangan": {
        "name": "Monumen Perjuangan Rakyat Jawa Barat",
        "location": "Kota Bandung, Jawa Barat",
        "filename": "monumen-perjuangan.webp",
        "photographer": "RiskiAndikaS",
        "source": "https://commons.wikimedia.org/wiki/File:Monumen_Perjuangan_Rakyat_Jawa_Barat.jpg",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
    },
    "tugu_kujang": {
        "name": "Tugu Kujang",
        "location": "Bogor, Jawa Barat",
        "filename": "tugu-kujang.webp",
        "photographer": "Disundarideket",
        "source": "https://commons.wikimedia.org/wiki/File:Tugu_Kujang,_the_landmark_of_the_rain_city;_Bogor.jpg",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
    },
    "kawah_putih": {
        "name": "Kawah Putih",
        "location": "Ciwidey, Kabupaten Bandung",
        "filename": "kawah-putih.webp",
        "photographer": "Abdurrozaqf",
        "source": "https://commons.wikimedia.org/wiki/File:Kawah_Putih_Ciwidey.jpg",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
    },
    "keraton_kasepuhan": {
        "name": "Keraton Kasepuhan",
        "location": "Kota Cirebon, Jawa Barat",
        "filename": "keraton-kasepuhan.webp",
        "photographer": "Kondephy",
        "source": "https://commons.wikimedia.org/wiki/File:Cirebon_Keraton_Kasepuhan.jpg",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
    },
    "situ_gunung": {
        "name": "Jembatan Gantung Situ Gunung",
        "location": "Kadudampit, Kabupaten Sukabumi",
        "filename": "situ-gunung.webp",
        "photographer": "Afrogindahood",
        "source": "https://commons.wikimedia.org/wiki/File:Situ_Gunung_Suspension_Bridge.jpg",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
    },
}
PROFILE_LANDMARKS = {
    "Seluruh Jawa Barat": "tugu_kujang",
    "Bandung": "kawah_putih",
    "Kota Bandung": "monumen_perjuangan",
    "Kota Bogor": "tugu_kujang",
    "Kota Cirebon": "keraton_kasepuhan",
    "Sukabumi": "situ_gunung",
}
PAGE_HERO_LANDMARKS = {
    "Dashboard": "gedung_sate",
    "Sejarah Jawa Barat": "gedung_sate",
    "Eksplorasi Data": "kawah_putih",
    "Regresi Linear": "keraton_kasepuhan",
    "Peringkat Daerah": "kawah_putih",
    "Analisis Klaster": "situ_gunung",
    "Analisis Runtun Waktu": "tugu_kujang",
    "Indikator Pembangunan": "monumen_perjuangan",
    "Laporan & Ekspor": "keraton_kasepuhan",
    "Data Statistik": "tugu_kujang",
    "Data BPS resmi": "situ_gunung",
    "Validasi Data": "monumen_perjuangan",
    "Informasi Portal": "keraton_kasepuhan",
}
INDICATOR_PALETTES = {
    "kemiskinan": ["#FCFBF7", "#F5F2E8", "#E1E7D8", "#C2D0BE", "#96AE96", "#64836B", "#123F32"],
    "ipm": ["#FCFBF7", "#F5F2E8", "#E1E7D8", "#C2D0BE", "#96AE96", "#64836B", "#123F32"],
    "pdrb": ["#FCFBF7", "#F5F2E8", "#E1E7D8", "#C2D0BE", "#96AE96", "#64836B", "#123F32"],
    "penduduk": ["#FCFBF7", "#F5F2E8", "#E1E7D8", "#C2D0BE", "#96AE96", "#64836B"],
    "bps": ["#FCFBF7", "#F5F2E8", "#E1E7D8", "#C2D0BE", "#96AE96", "#64836B", "#123F32"],
}
INDICATOR_LINE_COLORS = {
    "kemiskinan": "#1C5140",
    "ipm": "#1C5140",
    "pdrb": "#1C5140",
    "penduduk": "#1C5140",
}
CATEGORICAL_COLORS = ["#123F32", "#64836B", "#C6A15B", "#85877E", "#9DAA96", "#1C5140"]
CLUSTER_COLORS = CATEGORICAL_COLORS


def load_css():
    css_path = os.path.join(BASE_DIR, "style.css")
    with open(css_path, encoding="utf-8") as css_file:
        st.markdown(f"<style>{css_file.read()}</style>", unsafe_allow_html=True)


def _sync_primary_navigation_from_desktop():
    st.session_state["primary_navigation_mobile"] = st.session_state["primary_navigation"]


def _sync_primary_navigation_from_mobile():
    st.session_state["primary_navigation"] = st.session_state["primary_navigation_mobile"]


def _sync_analysis_navigation_from_desktop():
    st.session_state["analysis_navigation_mobile"] = st.session_state["analysis_navigation"]


def _sync_analysis_navigation_from_mobile():
    st.session_state["analysis_navigation"] = st.session_state["analysis_navigation_mobile"]


def _sync_data_navigation_from_desktop():
    st.session_state["data_navigation_mobile"] = st.session_state["data_navigation"]


def _sync_data_navigation_from_mobile():
    st.session_state["data_navigation"] = st.session_state["data_navigation_mobile"]


@st.cache_data(show_spinner=False)
def load_local_image(filename):
    image_path = os.path.join(IMAGE_DIR, filename)
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode("ascii")


def load_data():
    validation = load_validation_log()
    expected_hash = validation.get("processed_sha256") if validation else None
    if not expected_hash:
        raise ValueError("Hash dataset olahan tidak tersedia pada log validasi.")
    if _file_sha256(DATA_PATH) != expected_hash:
        raise ValueError(
            "Hash dataset olahan tidak cocok dengan log validasi; "
            "data tidak dimuat."
        )
    return prepare_data(pd.read_csv(DATA_PATH))


def _file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_bps_publication_bundle():
    with open(BPS_PROVENANCE_PATH, encoding="utf-8") as source:
        manifest = json.load(source)
    validation_status = manifest.get("validation", {}).get("status")
    if validation_status not in {"passed", "passed_with_warnings"}:
        raise ValueError(
            "Ekstrak BPS tidak lolos validasi; berkas tidak dimuat ke dashboard."
        )

    for path, hash_key in (
        (BPS_DATA_PATH, "observations_sha256"),
        (BPS_COMPARISON_PATH, "manual_comparison_sha256"),
        (BPS_OVERLAP_AUDIT_PATH, "cross_table_overlap_audit_sha256"),
    ):
        expected_hash = manifest.get(hash_key)
        if not expected_hash:
            raise ValueError(f"Hash verifikasi {os.path.basename(path)} tidak tersedia.")
        if _file_sha256(path) != expected_hash:
            raise ValueError(
                f"Hash {os.path.basename(path)} tidak cocok dengan provenance; "
                "berkas tidak dimuat."
            )

    observations = pd.read_csv(BPS_DATA_PATH)
    comparisons = pd.read_csv(BPS_COMPARISON_PATH)
    overlap_audit = pd.read_csv(BPS_OVERLAP_AUDIT_PATH)
    required_columns = {
        "table_key",
        "table_no",
        "indicator_id",
        "indicator_name",
        "region_name",
        "region_type",
        "observation_period",
        "value",
        "unit",
        "value_status",
        "source_value",
        "source_pdf_page",
    }
    if not required_columns.issubset(observations.columns):
        raise ValueError("Skema ekstrak BPS tidak lengkap; berkas tidak dimuat.")
    required_overlap_columns = {
        "indicator_id",
        "region_name",
        "observation_period",
        "left_table_no",
        "left_value",
        "right_table_no",
        "right_value",
        "comparison_status",
    }
    if not required_overlap_columns.issubset(overlap_audit.columns):
        raise ValueError("Skema audit tumpang-tindih BPS tidak lengkap.")
    observations["value"] = pd.to_numeric(observations["value"], errors="coerce")
    return observations, comparisons, overlap_audit, manifest


def prepare_bps_dashboard_series(observations, comparisons, manifest, region_names):
    prepared = {}
    expected_regions = set(region_names)
    if len(expected_regions) != 27:
        raise ValueError("Peta dashboard tidak berisi tepat 27 kabupaten/kota.")

    for spec in BPS_DASHBOARD_SERIES:
        rows = observations[
            (observations["table_key"] == spec["table_key"])
            & (observations["indicator_id"] == spec["indicator_id"])
        ].copy()
        if rows.empty:
            if spec.get("priority"):
                raise ValueError(f"Data prioritas BPS tidak ditemukan: {spec['label']}.")
            continue
        if set(rows["unit"].dropna().astype(str)) != {spec["unit"]}:
            raise ValueError(f"Satuan BPS tidak sesuai untuk {spec['label']}.")
        source_ids = set(rows["source_id"].dropna().astype(str))
        if (
            len(source_ids) != 1
            or not source_ids.issubset(manifest.get("publications", {}))
        ):
            raise ValueError(f"Sumber publikasi tidak sesuai untuk {spec['label']}.")
        source_id = next(iter(source_ids))

        regional = rows[rows["region_type"].isin(["kabupaten", "kota"])]
        if spec.get("priority"):
            candidate_periods = spec["expected_periods"]
        else:
            allowed = spec.get("allowed_periods")
            candidate_periods = (
                allowed
                if allowed is not None
                else sorted(regional["observation_period"].dropna().astype(str).unique())
            )

        eligible_periods = []
        for period in candidate_periods:
            period_rows = regional[
                regional["observation_period"].astype(str) == str(period)
            ]
            names = set(period_rows["region_name"].dropna().astype(str))
            complete = (
                len(period_rows) == 27
                and names == expected_regions
                and period_rows["value_status"].eq("numeric").all()
                and period_rows["value"].notna().all()
                and period_rows["source_pdf_page"].notna().all()
            )
            if complete:
                eligible_periods.append(str(period))

        if spec.get("priority"):
            if eligible_periods != spec["expected_periods"]:
                raise ValueError(
                    f"Cakupan periode prioritas {spec['label']} berubah; "
                    f"harus {spec['expected_periods']}, tersedia {eligible_periods}."
                )
            manual_rows = comparisons[
                comparisons["indicator_id"] == spec["indicator_id"]
            ].copy()
            manual_rows["year"] = (
                manual_rows["year"].astype(str).str.replace(r"\.0$", "", regex=True)
            )
            if (
                len(manual_rows) != spec["expected_manual_matches"]
                or not manual_rows["comparison_status"].eq("same").all()
                or not manual_rows["manual_unit"].astype(str).eq(spec["unit"]).all()
                or not manual_rows["bps_unit"].astype(str).eq(spec["unit"]).all()
                or set(manual_rows["year"]) != set(spec["expected_periods"])
            ):
                raise ValueError(
                    f"Perbandingan arsip manual dan BPS belum lolos untuk {spec['label']}."
                )
        elif not eligible_periods:
            continue

        table_metadata = next(
            (
                item for item in manifest.get("validation", {}).get("tables", [])
                if item.get("table_key") == spec["table_key"]
                and item.get("source_id") == source_id
            ),
            None,
        )
        if table_metadata is None:
            raise ValueError(f"Metadata tabel BPS tidak ditemukan untuk {spec['label']}.")

        prepared[spec["label"]] = {
            **spec,
            "data": rows,
            "eligible_periods": eligible_periods,
            "table_metadata": table_metadata,
        }

    required_priority = {
        spec["label"] for spec in BPS_DASHBOARD_SERIES if spec.get("priority")
    }
    if not required_priority.issubset(prepared):
        raise ValueError("Satu atau lebih indikator utama BPS tidak siap ditampilkan.")
    return prepared


def bps_dashboard_period_status(series, period):
    rows = series["data"][
        series["data"]["observation_period"].astype(str) == str(period)
    ]
    notes = []
    if "source_note" in rows:
        notes = [
            str(note).replace("\ufffd", "—").strip()
            for note in rows["source_note"].dropna().unique()
            if str(note).strip()
        ]
    if notes:
        if any("sementara" in note.casefold() for note in notes):
            return "BPS 2026"
        return " · ".join(notes)
    if series["label"] == "Jumlah penduduk":
        return "Proyeksi penduduk"
    return "Nilai numerik · cakupan 27 kabupaten/kota lengkap"


def add_map_ui_styles(map_view):
    map_view.get_root().header.add_child(
        Element(
            """
            <style>
              .leaflet-top.leaflet-left {
                top: 0;
                left: 0;
              }
              .leaflet-top.leaflet-left > .leaflet-control {
                margin: 12px 0 0 12px !important;
              }
              .leaflet-control-zoom a,
              .leaflet-bar a {
                width: 32px !important;
                height: 32px !important;
                line-height: 32px !important;
              }
              .leaflet-control.legend {
                position: fixed !important;
                top: auto !important;
                right: auto !important;
                bottom: 12px !important;
                left: 12px !important;
                z-index: 1000;
                max-width: calc(100vw - 24px);
                margin: 0 !important;
                padding: 8px 10px;
                overflow: hidden;
                border: 1px solid rgba(11, 59, 46, .12);
                border-radius: 10px;
                background: rgba(255, 255, 255, .96);
                box-shadow: 0 4px 14px rgba(11, 59, 46, .12);
                box-sizing: border-box;
              }
              .leaflet-control.legend svg#legend {
                display: block;
                width: min(450px, calc(100vw - 44px)) !important;
                max-width: calc(100vw - 24px);
                height: auto !important;
              }
              .leaflet-control.legend .key rect {
                height: 8px !important;
              }
              .leaflet-control.legend .tick text,
              .leaflet-control.legend .caption {
                font-size: 11px !important;
              }
            </style>
            """
        ),
        name="jabar-map-ui-styles",
    )


def format_dashboard_periods(periods):
    normalized = [str(period) for period in periods]
    if normalized and all(period.isdigit() for period in normalized):
        years = [int(period) for period in normalized]
        if years == list(range(years[0], years[-1] + 1)):
            return f"{years[0]}–{years[-1]}"
    return ", ".join(normalized)


def build_bps_dashboard_source_groups(series_by_label, manifest, overlap_audit):
    groups = {}
    for series in series_by_label.values():
        rows = series["data"]
        for source_id in sorted(rows["source_id"].dropna().astype(str).unique()):
            publication = manifest.get("publications", {}).get(source_id)
            if publication is None:
                raise ValueError(f"Metadata publikasi BPS tidak ditemukan: {source_id}.")

            source_rows = rows[rows["source_id"].astype(str) == source_id]
            indicator_names = source_rows["indicator_name"].dropna().astype(str).unique()
            if len(indicator_names) != 1:
                raise ValueError(
                    f"Nama indikator pada metadata sumber tidak tunggal: {series['indicator_id']}."
                )

            periods = [
                period for period in series["eligible_periods"]
                if source_rows["observation_period"].astype(str).eq(str(period)).any()
            ]
            pages = set()
            for page in source_rows["source_pdf_page"].dropna():
                try:
                    pages.add(str(int(float(page))))
                except (TypeError, ValueError):
                    pages.add(str(page))
            if not pages:
                pages.update(
                    str(page) for page in series["table_metadata"].get("pages", [])
                )

            status_by_period = []
            for period in periods:
                period_rows = source_rows[
                    source_rows["observation_period"].astype(str) == str(period)
                ]
                notes = [
                    str(note).replace("\ufffd", "—").strip()
                    for note in period_rows.get(
                        "source_note", pd.Series(dtype=str)
                    ).dropna().unique()
                    if str(note).strip()
                ]
                if notes:
                    note_label = (
                        "BPS 2026"
                        if any("sementara" in note.casefold() for note in notes)
                        else "; ".join(notes)
                    )
                    status_by_period.append(f"{period}: {note_label}")
                elif "proyeksi" in str(series["table_metadata"].get("note", "")).lower():
                    status_by_period.append(f"{period}: proyeksi")

            group = groups.setdefault(
                source_id,
                {
                    "source_id": source_id,
                    "title": publication["title"],
                    "url": publication["url"],
                    "publication_number": publication.get("publication_number", ""),
                    "release_date": publication.get("release_date", ""),
                    "indicators": {},
                    "table_notes": {},
                },
            )
            table_key = series["table_key"]
            table_no = str(series["table_metadata"]["table_no"])
            group["indicators"][(table_key, series["indicator_id"])] = {
                "Nama indikator": indicator_names[0],
                "Nomor tabel": table_no,
                "Halaman publikasi (PDF)": ", ".join(sorted(pages)),
                "Satuan": ", ".join(sorted(source_rows["unit"].dropna().astype(str).unique())),
                "Periode data": format_dashboard_periods(periods),
                "Status": "; ".join(status_by_period) if status_by_period else "—",
            }
            note = str(series["table_metadata"].get("note", "")).replace(
                "\ufffd", "—"
            ).strip()
            if note:
                if "sementara" in note.casefold():
                    note = "Rilis BPS 2026"
                group["table_notes"][(table_no, note)] = {
                    "Nomor tabel": table_no,
                    "Catatan metodologi/sumber": note,
                }

    conflicts = overlap_audit[
        overlap_audit["comparison_status"].astype(str) != "same"
    ]
    conflict_rows = [
        {
            "Indikator": row["indicator_id"],
            "Wilayah": row["region_name"],
            "Periode": row["observation_period"],
            "Tabel kiri": row["left_table_no"],
            "Nilai kiri": row["left_value"],
            "Tabel kanan": row["right_table_no"],
            "Nilai kanan": row["right_value"],
            "Status": row["comparison_status"],
        }
        for _, row in conflicts.iterrows()
    ]

    source_groups = [
        {
            **group,
            "indicators": list(group["indicators"].values()),
            "table_notes": list(group["table_notes"].values()),
        }
        for group in sorted(groups.values(), key=lambda item: item["title"])
    ]
    return source_groups, conflict_rows


def get_dataset_file_update():
    """Return the processed CSV modification time, not extraction or BPS release date."""
    timestamp = os.path.getmtime(DATA_PATH)
    return datetime.fromtimestamp(timestamp).strftime("%d-%m-%Y %H:%M")


@st.cache_data
def load_provenance():
    with open(PROVENANCE_PATH, encoding="utf-8") as source:
        return json.load(source)


def load_validation_log():
    if not os.path.isfile(VALIDATION_LOG_PATH):
        return None
    with open(VALIDATION_LOG_PATH, encoding="utf-8") as source:
        return json.load(source)


@st.cache_data(show_spinner="Memuat batas wilayah Jawa Barat…")
def load_geojson():
    """Load full regional boundaries and simplify them by a small, topology-safe tolerance."""
    with open(GEOJSON_PATH, encoding="utf-8") as geojson_file:
        geojson = json.load(geojson_file)

    for feature in geojson.get("features", []):
        geometry = feature.get("geometry") or {}
        if geometry.get("type") in {"Polygon", "MultiPolygon"}:
            feature["geometry"] = mapping(
                shape(geometry).simplify(0.0001, preserve_topology=True)
            )
    return geojson


def number(value, decimals=0):
    value = f"{value:,.{decimals}f}"
    return value.replace(",", "X").replace(".", ",").replace("X", ".")


def probability_label(value):
    return "< 0,0001" if value < 0.0001 else number(value, 4)


def card(label, value, change=None, good=True, caption=""):
    if change is None:
        delta_html = ""
    else:
        color_class = "neutral" if good is None else "good" if good else "bad"
        delta_html = f'<span class="delta {color_class}">{change}</span>'
    return textwrap.dedent(f"""
        <div class="metric-card">
          <div class="metric-top"><span class="metric-label">{html.escape(label)}</span></div>
          <div class="metric-value">{html.escape(value)}</div>
          <div class="metric-foot">{delta_html}<span class="metric-caption">{html.escape(caption)}</span></div>
        </div>
        """).strip()


def stat_card(
    label,
    value,
    unit="",
    source="",
    table_ref="",
    status="",
    variant="default",
    delta=None,
):
    variant_class = "stat-card--primary" if variant == "primary" else "stat-card--default"
    delta_html = (
        f'<span class="stat-card-delta">{html.escape(delta)}</span>'
        if delta else ""
    )
    unit_html = f'<span class="metric-unit">{html.escape(unit)}</span>' if unit else ""
    source_parts = [part for part in (source, f"Tabel {table_ref}" if table_ref else "") if part]
    source_html = " · ".join(source_parts)
    return textwrap.dedent(f"""
        <article class="metric-card stat-card {variant_class}">
          <div class="metric-top">
            <span class="metric-label">{html.escape(label)}</span>
            {delta_html}
          </div>
          <div class="metric-value">
            <span>{html.escape(value)}</span>{unit_html}
          </div>
          <div class="metric-foot">
            <span class="metric-caption">{html.escape(status)}</span>
            <span class="metric-source">{html.escape(source_html)}</span>
          </div>
        </article>
        """).strip()


def PageShell(primary_options, analysis_options, data_options, logo_markup):
    with st.container(key="portal-navbar"):
        brand_column, navigation_column, status_column = st.columns(
            [1.35, 3.8, 1.05], vertical_alignment="center"
        )
        with brand_column:
            st.markdown(
                '<a class="portal-nav-brand" id="site-top" href="#site-top">'
                f'{logo_markup}<span>Potret Jawa Barat</span></a>',
                unsafe_allow_html=True,
            )
        with navigation_column:
            with st.container(key="portal-desktop-nav"):
                st.radio(
                    "Navigasi Portal",
                    primary_options,
                    horizontal=True,
                    label_visibility="collapsed",
                    key="primary_navigation",
                    on_change=_sync_primary_navigation_from_desktop,
                )
            with st.container(key="portal-mobile-menu"):
                with st.popover("Menu", use_container_width=True):
                    st.radio(
                        "Navigasi situs",
                        primary_options,
                        label_visibility="collapsed",
                        key="primary_navigation_mobile",
                        on_change=_sync_primary_navigation_from_mobile,
                    )
                    mobile_section = st.session_state["primary_navigation_mobile"]
                    if mobile_section == "Analisis":
                        st.radio(
                            "Jenis analisis",
                            analysis_options,
                            label_visibility="collapsed",
                            key="analysis_navigation_mobile",
                            on_change=_sync_analysis_navigation_from_mobile,
                        )
                    elif mobile_section == "Data":
                        st.radio(
                            "Informasi data",
                            data_options,
                            label_visibility="collapsed",
                            key="data_navigation_mobile",
                            on_change=_sync_data_navigation_from_mobile,
                        )
        with status_column:
            st.markdown(
                '<span class="portal-status-pill">BPS 2026</span>',
                unsafe_allow_html=True,
            )


def PageHero(
    *,
    title,
    subtitle,
    badges,
    image,
    image_alt,
    eyebrow="POTRET JAWA BARAT",
    page_id="portal-top",
    breadcrumb="",
):
    badge_markup = "".join(
        f'<span><small>{html.escape(label)}</small><b>{html.escape(value)}</b></span>'
        for label, value in badges
    )
    st.markdown(
        '<section class="page-hero" '
        f'id="{html.escape(page_id)}" aria-labelledby="page-hero-title">'
        '<div class="page-hero-copy">'
        f'{breadcrumb}'
        f'<span class="page-hero-eyebrow">{html.escape(eyebrow)}</span>'
        f'<h1 id="page-hero-title">{html.escape(title)}</h1>'
        f'<p>{html.escape(subtitle)}</p>'
        f'<div class="page-hero-meta">{badge_markup}</div>'
        '</div>'
        '<div class="page-hero-image-wrap">'
        f'<img class="page-hero-image" src="data:image/webp;base64,{image}" '
        f'alt="{html.escape(image_alt)}">'
        '</div>'
        '</section>',
        unsafe_allow_html=True,
    )


def FilterBar(key, title=None, subtitle=None):
    container = st.container(key=f"filter-bar-{key}")
    if title:
        subtitle_html = (
            f'<span>{html.escape(subtitle)}</span>' if subtitle else ""
        )
        container.markdown(
            f'<div class="portal-filter-heading"><b>{html.escape(title)}</b>'
            f'{subtitle_html}</div>',
            unsafe_allow_html=True,
        )
    return container


def dashboard_filter_bar(scope_options, year_options, saved_scope, saved_year):
    with FilterBar("shared", "Sesuaikan data", "Pilih wilayah dan tahun"):
        filter_columns = st.columns([1.25, .75, 1.5], gap="medium")
        with filter_columns[0]:
            selected_scope = st.selectbox(
                "Wilayah",
                scope_options,
                index=scope_options.index(saved_scope),
                key="portal_scope",
            )
        with filter_columns[1]:
            selected_year = st.selectbox(
                "Tahun ringkasan",
                year_options,
                index=year_options.index(saved_year),
                key="portal_year",
            )
        filter_columns[2].markdown(
            '<div class="portal-filter-source dashboard-filter-source">'
            '<span>✓ BPS 2026 · 27 kab/kota</span></div>',
            unsafe_allow_html=True,
        )
    return selected_scope, selected_year


def chart_style(fig, height=300, dark=False):
    if dark:
        paper, plot, font, grid = "#123F32", "#123F32", "#FCFBF7", "rgba(255,255,255,.16)"
    else:
        paper, plot, font, grid = "rgba(0,0,0,0)", "rgba(0,0,0,0)", "#0B3B2E", "#D9DED5"
    fig.update_layout(
        template="plotly_dark" if dark else "plotly_white",
        paper_bgcolor=paper,
        plot_bgcolor=plot,
        separators=",.",
        font=dict(family="Segoe UI, Arial, sans-serif", color=font, size=12),
        colorway=CATEGORICAL_COLORS,
        height=height,
        margin=dict(l=14, r=16, t=16, b=18),
        hoverlabel=dict(bgcolor="#123F32", bordercolor="#C6A15B", font_color="#FCFBF7"),
        legend=dict(font=dict(color=font, size=11)),
        showlegend=(
            fig.layout.showlegend
            if fig.layout.showlegend is not None
            else len({
                trace.name for trace in fig.data
                if trace.name and trace.showlegend is not False
            }) > 1
        ),
    )
    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        showline=False,
        linecolor=grid,
        tickfont=dict(color=font, size=12),
        title_font=dict(color="#0B3B2E", size=12),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor=grid,
        zeroline=False,
        showline=False,
        tickfont=dict(color=font, size=12),
        title_font=dict(color="#0B3B2E", size=12),
    )
    return fig


def rank_bar_colors(values, names=None, focus_name=None):
    numeric_values = [float(value) for value in values]
    minimum = min(numeric_values)
    maximum = max(numeric_values)
    labels = list(names) if names is not None else [None] * len(numeric_values)
    colors = []
    for value, label in zip(numeric_values, labels):
        if focus_name and label == focus_name:
            colors.append("#C6A15B")
        elif value == maximum:
            colors.append("#123F32")
        elif value == minimum:
            colors.append("#A9BBA3")
        else:
            colors.append("#64836B")
    return colors


def chart(fig, height=300, dark=False):
    chart_style(fig, height, dark)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def plotly_indicator_scale(indicator):
    colors = INDICATOR_PALETTES[indicator]
    return [[index / (len(colors) - 1), color] for index, color in enumerate(colors)]


class ResetViewControl(MacroElement):
    def __init__(self, bounds):
        super().__init__()
        self._name = "ResetViewControl"
        self.bounds = bounds
        self._template = Template(
            """
            {% macro script(this, kwargs) %}
            var resetControl = L.control({position: 'topleft'});
            resetControl.onAdd = function(map) {
                var container = L.DomUtil.create('div', 'leaflet-bar');
                var button = L.DomUtil.create('button', '', container);
                button.type = 'button';
                button.textContent = 'Seluruh Wilayah';
                button.title = 'Kembalikan tampilan ke seluruh Jawa Barat';
                button.setAttribute('aria-label', button.title);
                button.style.cssText = 'height:32px;padding:0 10px;border:0;background:#FCFBF7;color:#26352D;font:600 11px Segoe UI,Arial,sans-serif;cursor:pointer;white-space:nowrap';
                L.DomEvent.disableClickPropagation(container);
                L.DomEvent.on(button, 'click', function() {
                    map.fitBounds({{ this.bounds|tojson }}, {padding: [16, 16]});
                });
                return container;
            };
            resetControl.addTo({{ this._parent.get_name() }});
            {% endmacro %}
            """
        )


def geojson_bounds(geojson):
    longitudes = []
    latitudes = []
    for feature in geojson.get("features", []):
        geometry = feature.get("geometry") or {}
        coordinates = geometry.get("coordinates", [])
        polygons = [coordinates] if geometry.get("type") == "Polygon" else coordinates
        for polygon in polygons:
            for ring in polygon:
                longitudes.extend(point[0] for point in ring)
                latitudes.extend(point[1] for point in ring)
    if not longitudes or not latitudes:
        raise ValueError("GeoJSON tidak memiliki koordinat batas wilayah.")
    return [[min(latitudes), min(longitudes)], [max(latitudes), max(longitudes)]]


def render_region_map(frame, indicator, title, key, height=470, decimals=None):
    values = frame.set_index("kab_kota")[indicator].astype(float)
    if indicator == "penduduk":
        values = values / 1_000_000
    geojson = copy.deepcopy(load_geojson())
    geo_names = {
        feature.get("properties", {}).get("kab_kota")
        for feature in geojson.get("features", [])
    }
    data_names = set(values.index)
    if geo_names != data_names:
        missing = sorted(data_names - geo_names)
        extra = sorted(geo_names - data_names)
        raise ValueError(
            f"Nama wilayah GeoJSON dan dataset tidak cocok. "
            f"Tidak ada di GeoJSON: {missing}; tidak ada di data: {extra}."
        )

    if decimals is None:
        decimals = 2 if indicator in {"ipm", "kemiskinan"} else 1
    for feature in geojson["features"]:
        properties = feature["properties"]
        value = float(values.loc[properties["kab_kota"]])
        properties["map_value"] = value
        properties["map_value_text"] = number(value, decimals)

    minimum = float(values.min())
    maximum = float(values.max())
    observed_minimum = minimum
    observed_maximum = maximum
    if minimum == maximum:
        minimum -= .5
        maximum += .5
    colormap = branca.colormap.LinearColormap(
        INDICATOR_PALETTES[indicator],
        vmin=minimum,
        vmax=maximum,
        caption=(
            f"{title} · rentang {number(observed_minimum, decimals)}–"
            f"{number(observed_maximum, decimals)}"
        ),
    )
    bounds = geojson_bounds(geojson)
    center = [
        (bounds[0][0] + bounds[1][0]) / 2,
        (bounds[0][1] + bounds[1][1]) / 2,
    ]
    map_view = folium.Map(
        location=center,
        tiles=None,
        zoom_start=7,
        min_zoom=5,
        max_zoom=18,
        control_scale=True,
        prefer_canvas=True,
    )
    add_map_ui_styles(map_view)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap", control=True).add_to(map_view)
    folium.GeoJson(
        geojson,
        name=title,
        style_function=lambda feature: {
            "fillColor": colormap(feature["properties"]["map_value"]),
            "color": "#123F32",
            "weight": 1.15,
            "opacity": .95,
            "fillOpacity": .52,
        },
        highlight_function=lambda _: {
            "weight": 2.5,
            "color": "#1C5140",
            "fillOpacity": .84,
        },
        tooltip=folium.GeoJsonTooltip(
            fields=["kab_kota", "map_value_text"],
            aliases=["Kabupaten/kota: ", f"{title}: "],
            sticky=False,
            style="font-family: Segoe UI, Arial, sans-serif; font-size: 12px;",
        ),
        popup=folium.GeoJsonPopup(
            fields=["kab_kota", "map_value_text"],
            aliases=["Kabupaten/kota: ", f"{title}: "],
            labels=True,
        ),
        show=True,
    ).add_to(map_view)
    colormap.add_to(map_view)
    map_view.fit_bounds(bounds, padding=(16, 16))
    ResetViewControl(bounds).add_to(map_view)
    folium.LayerControl(position="topright", collapsed=True).add_to(map_view)
    st_folium(
        map_view,
        key=key,
        height=height,
        width=None,
        use_container_width=True,
        returned_objects=[],
    )


def render_cluster_map(frame, key, height=450):
    cluster_by_region = frame.set_index("kab_kota")["Klaster"]
    geojson = copy.deepcopy(load_geojson())
    geo_names = {
        feature.get("properties", {}).get("kab_kota")
        for feature in geojson.get("features", [])
    }
    if geo_names != set(cluster_by_region.index):
        raise ValueError("Nama wilayah pada hasil klaster tidak cocok dengan GeoJSON.")

    cluster_names = sorted(cluster_by_region.unique())
    cluster_colors = {
        name: CLUSTER_COLORS[index % len(CLUSTER_COLORS)]
        for index, name in enumerate(cluster_names)
    }
    for feature in geojson["features"]:
        properties = feature["properties"]
        properties["cluster_label"] = cluster_by_region.loc[properties["kab_kota"]]

    bounds = geojson_bounds(geojson)
    center = [
        (bounds[0][0] + bounds[1][0]) / 2,
        (bounds[0][1] + bounds[1][1]) / 2,
    ]
    map_view = folium.Map(
        location=center,
        tiles=None,
        zoom_start=7,
        min_zoom=5,
        max_zoom=18,
        control_scale=True,
        prefer_canvas=True,
    )
    add_map_ui_styles(map_view)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap", control=True).add_to(map_view)
    folium.GeoJson(
        geojson,
        name="Klaster wilayah",
        style_function=lambda feature: {
            "fillColor": cluster_colors[feature["properties"]["cluster_label"]],
            "color": "#123F32",
            "weight": 1.15,
            "opacity": .95,
            "fillOpacity": .65,
        },
        highlight_function=lambda _: {
            "weight": 2.5,
            "color": "#1C5140",
            "fillOpacity": .88,
        },
        tooltip=folium.GeoJsonTooltip(
            fields=["kab_kota", "cluster_label"],
            aliases=["Kabupaten/kota: ", "Klaster: "],
            sticky=False,
            style="font-family: Segoe UI, Arial, sans-serif; font-size: 12px;",
        ),
        show=True,
    ).add_to(map_view)
    map_view.fit_bounds(bounds, padding=(16, 16))
    ResetViewControl(bounds).add_to(map_view)
    folium.LayerControl(position="topright", collapsed=True).add_to(map_view)
    st_folium(
        map_view,
        key=key,
        height=height,
        width=None,
        use_container_width=True,
        returned_objects=[],
    )


def format_year_axis(fig, years):
    year_values = [int(year) for year in years]
    if not year_values:
        return fig
    x_range = (
        [year_values[0] - .15, year_values[-1] + .15]
        if len(year_values) > 1
        else [year_values[0] - .5, year_values[0] + .5]
    )
    fig.update_xaxes(
        type="linear",
        title="Tahun",
        tickmode="array",
        tickvals=year_values,
        ticktext=[str(year) for year in year_values],
        range=x_range,
    )
    return fig


def section_title(title, note=""):
    note_html = f'<span class="section-note">{html.escape(note)}</span>' if note else ""
    st.markdown(
        f'<div class="section-title"><h2>{html.escape(title)}</h2>{note_html}</div>',
        unsafe_allow_html=True,
    )


def summarize(frame):
    return pd.Series({
        "ipm": frame["ipm"].mean(),
        "pdrb": frame["pdrb"].mean(),
        "kemiskinan": frame["kemiskinan"].mean(),
        "penduduk": frame["penduduk"].sum(),
    })


def regional_series(frame):
    return frame.groupby("tahun", as_index=False).agg(
        ipm=("ipm", "mean"),
        pdrb=("pdrb", "mean"),
        kemiskinan=("kemiskinan", "mean"),
        penduduk=("penduduk", "sum"),
    ).sort_values("tahun")


def location_rank(frame, column, location, ascending=True):
    matches = frame.loc[frame["kab_kota"] == location, column]
    if matches.empty:
        return None
    ranks = frame[column].rank(method="min", ascending=ascending)
    return int(ranks.loc[matches.index[0]])


def kmeans_labels(values, cluster_count, random_state=42, n_init=20):
    if cluster_count < 1 or cluster_count > len(values):
        raise ValueError("Jumlah klaster harus berada di antara 1 dan jumlah observasi.")
    rng = np.random.default_rng(random_state)
    best_labels = None
    best_inertia = float("inf")
    fallback_labels = None

    for _ in range(n_init):
        centers = values[rng.choice(len(values), size=cluster_count, replace=False)].copy()
        for _ in range(100):
            distances = ((values[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
            labels = distances.argmin(axis=1)
            counts = np.bincount(labels, minlength=cluster_count)
            for empty_cluster in np.flatnonzero(counts == 0):
                nearest_distances = distances.min(axis=1)
                candidates = np.argsort(nearest_distances)[::-1]
                donor = next(index for index in candidates if counts[labels[index]] > 1)
                counts[labels[donor]] -= 1
                labels[donor] = empty_cluster
                counts[empty_cluster] += 1
            new_centers = np.array([
                values[labels == index].mean(axis=0) for index in range(cluster_count)
            ])
            if np.allclose(new_centers, centers):
                centers = new_centers
                break
            centers = new_centers

        distances = ((values[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        labels = distances.argmin(axis=1)
        if fallback_labels is None:
            fallback_labels = labels.copy()
        if len(np.unique(labels)) != cluster_count:
            continue
        inertia = float(distances[np.arange(len(values)), labels].sum())
        if inertia < best_inertia:
            best_labels = labels.copy()
            best_inertia = inertia

    if best_labels is not None:
        return best_labels
    if fallback_labels is not None:
        return fallback_labels
    raise RuntimeError("K-means tidak menghasilkan pengelompokan.")


def silhouette_score(values, labels):
    clusters = np.unique(labels)
    if len(clusters) < 2 or len(clusters) >= len(labels):
        return None

    distances = squareform(pdist(values))
    scores = []
    for index, label in enumerate(labels):
        same_cluster = np.flatnonzero(labels == label)
        same_cluster = same_cluster[same_cluster != index]
        if len(same_cluster) == 0:
            scores.append(0.0)
            continue
        within_distance = distances[index, same_cluster].mean()
        nearest_other_distance = min(
            distances[index, labels == other_label].mean()
            for other_label in clusters
            if other_label != label
        )
        denominator = max(within_distance, nearest_other_distance)
        scores.append(
            (nearest_other_distance - within_distance) / denominator
            if denominator else 0.0
        )
    return float(np.mean(scores))


load_css()
try:
    data, data_quality = load_data()
except (OSError, ValueError, json.JSONDecodeError) as error:
    st.error(f"Dataset aktif tidak dimuat: {html.escape(str(error))}")
    st.stop()
provenance = load_provenance()
validation_log = load_validation_log()
if data.empty:
    st.error("Dataset tidak berisi baris yang dapat ditampilkan.")
    st.stop()

all_years = sorted(data["tahun"].unique())
locations = sorted(data["kab_kota"].unique())
geo_names = [
    feature.get("properties", {}).get("kab_kota")
    for feature in load_geojson().get("features", [])
]
data_quality = compare_region_names(data_quality, locations, geo_names)
completeness = check_panel_completeness(data, geo_names)
unit_consistency = check_unit_consistency(data, provenance)
data_quality["completeness"] = completeness
data_quality["unit_consistency"] = unit_consistency
if completeness["missing_combination_count"]:
    data_quality["blocking_issues"] = [
        *data_quality["blocking_issues"],
        "missing_region_year_combinations",
    ]
if not unit_consistency["is_valid"]:
    data_quality["blocking_issues"] = [
        *data_quality["blocking_issues"],
        *unit_consistency["blocking_issues"],
    ]
data_quality["is_valid"] = not data_quality["blocking_issues"]
if not data_quality["is_valid"]:
    st.error(
        "Data belum lolos validasi; analisis dihentikan agar hasil tidak memakai "
        "baris yang tidak valid."
    )
    st.dataframe(
        pd.DataFrame({
            "Pemeriksaan": [
                "Nilai kosong",
                "Nilai numerik tidak valid",
                "Nama wilayah kosong",
                "Duplikat baris",
                "Duplikat kabupaten/kota-tahun",
                "Nilai di luar rentang",
                "Wilayah yang tidak cocok dengan peta",
            ],
            "Jumlah": [
                sum(data_quality["missing_by_column"].values()),
                sum(data_quality["invalid_numeric_by_column"].values()),
                data_quality["blank_region_names"],
                data_quality["duplicate_rows"],
                data_quality["duplicate_region_year"],
                sum(data_quality["invalid_ranges"].values()),
                len(data_quality["missing_from_map"]) + len(data_quality["extra_in_map"]),
            ],
        }),
        hide_index=True,
        width="stretch",
    )
    st.stop()

scope_options = ["Seluruh Jawa Barat", *locations]
primary_options = ["Beranda", "Sejarah", "Wilayah", "Analisis", "Data"]
analysis_options = [
    "Eksplorasi Data",
    "Regresi Linear",
    "Analisis Klaster",
    "Runtun Waktu",
    "Peringkat wilayah",
    "Tren indikator",
]
data_options = [
    "Tabel statistik",
    "Data BPS resmi",
    "Validasi data",
    "Laporan & ekspor",
    "Sumber & definisi",
]

if "primary_navigation_mobile" not in st.session_state:
    st.session_state["primary_navigation_mobile"] = st.session_state.get(
        "primary_navigation", primary_options[0]
    )
if "analysis_navigation_mobile" not in st.session_state:
    st.session_state["analysis_navigation_mobile"] = st.session_state.get(
        "analysis_navigation", analysis_options[0]
    )
if "data_navigation_mobile" not in st.session_state:
    st.session_state["data_navigation_mobile"] = st.session_state.get(
        "data_navigation", data_options[0]
    )

logo_data = ""
if os.path.isfile(LOGO_PATH):
    with open(LOGO_PATH, "rb") as logo_file:
        logo_data = base64.b64encode(logo_file.read()).decode("ascii")
logo_markup = (
    f'<img class="portal-brand-logo" src="data:image/webp;base64,{logo_data}" alt="">'
    if logo_data else '<span class="portal-brand-logo-fallback">JB</span>'
)
PageShell(primary_options, analysis_options, data_options, logo_markup)

primary_section = st.session_state["primary_navigation"]

if primary_section == "Analisis":
    saved_analysis = st.session_state.get("analysis_navigation_value", analysis_options[0])
    if saved_analysis not in analysis_options:
        saved_analysis = analysis_options[0]
    analysis_view = st.session_state.get("analysis_navigation", saved_analysis)
    if analysis_view not in analysis_options:
        analysis_view = saved_analysis
    page = {
        "Eksplorasi Data": "Eksplorasi Data",
        "Regresi Linear": "Regresi Linear",
        "Analisis Klaster": "Analisis Klaster",
        "Runtun Waktu": "Analisis Runtun Waktu",
        "Peringkat wilayah": "Peringkat Daerah",
        "Tren indikator": "Indikator Pembangunan",
    }[analysis_view]
elif primary_section == "Data":
    saved_data_view = st.session_state.get("data_navigation_value", data_options[0])
    if saved_data_view not in data_options:
        saved_data_view = data_options[0]
    data_view = st.session_state.get("data_navigation", saved_data_view)
    if data_view not in data_options:
        data_view = saved_data_view
    page = {
        "Tabel statistik": "Data Statistik",
        "Data BPS resmi": "Data BPS resmi",
        "Validasi data": "Validasi Data",
        "Laporan & ekspor": "Laporan & Ekspor",
        "Sumber & definisi": "Informasi Portal",
    }[data_view]
else:
    page = {
        "Beranda": "Dashboard",
        "Wilayah": "Profil Wilayah",
        "Sejarah": "Sejarah Jawa Barat",
    }[primary_section]

dashboard_bps_series = {}
dashboard_bps_manifest = None
if page == "Dashboard":
    try:
        (
            dashboard_bps_observations,
            dashboard_bps_comparisons,
            dashboard_bps_overlap_audit,
            dashboard_bps_manifest,
        ) = load_bps_publication_bundle()
        dashboard_bps_series = prepare_bps_dashboard_series(
            dashboard_bps_observations,
            dashboard_bps_comparisons,
            dashboard_bps_manifest,
            locations,
        )
    except (OSError, KeyError, ValueError) as error:
        st.error(f"Data BPS untuk Dashboard belum dapat diverifikasi: {error}")
        st.stop()

selected_indicator = "IPM"
hero_slot = st.container()
subnav_slot = (
    st.container(key="portal-subnav")
    if primary_section in {"Analisis", "Data"}
    else None
)
if page == "Dashboard":
    year_options = sorted(
        set.intersection(*[
            {
                int(period)
                for period in dashboard_bps_series[label]["eligible_periods"]
                if period.isdigit()
            }
            for label in ("PDRB per Kapita", "IPM", "Kemiskinan", "Jumlah penduduk")
        ])
    )
    saved_scope = st.session_state.get("portal_scope_value", scope_options[0])
    if saved_scope not in scope_options:
        saved_scope = scope_options[0]
    saved_year = st.session_state.get("portal_year_value", year_options[-1])
    if saved_year not in year_options:
        saved_year = year_options[-1]
    selected_scope, selected_year = dashboard_filter_bar(
        scope_options, year_options, saved_scope, saved_year
    )
    st.session_state["portal_scope_value"] = selected_scope
    st.session_state["portal_year_value"] = selected_year
elif page not in {"Sejarah Jawa Barat", "Data Statistik", "Validasi Data", "Data BPS resmi"}:
    page_filter = FilterBar(
        "shared",
        "Sesuaikan data",
        "Pilih wilayah dan tahun; ringkasan, peta, serta grafik akan mengikuti pilihanmu.",
    )
    filter_columns = page_filter.columns([1.25, .85, 2], gap="medium")
    saved_scope = st.session_state.get("portal_scope_value", scope_options[0])
    if saved_scope not in scope_options:
        saved_scope = scope_options[0]
    year_options = all_years
    saved_year = st.session_state.get("portal_year_value", year_options[-1])
    if saved_year not in year_options:
        saved_year = year_options[-1]
    with filter_columns[0]:
        selected_scope = st.selectbox(
            "Wilayah", scope_options, index=scope_options.index(saved_scope), key="portal_scope",
        )
    with filter_columns[1]:
        selected_year = st.selectbox(
            "Tahun arsip manual" if page == "Informasi Portal" else "Tahun Data",
            year_options,
            index=year_options.index(saved_year),
            key="portal_year",
        )
    st.session_state["portal_scope_value"] = selected_scope
    st.session_state["portal_year_value"] = selected_year
    source_column = filter_columns[2]
    with source_column:
        if page == "Informasi Portal":
            st.markdown(
                '<div class="portal-filter-source"><span>✓</span><div><b>Sumber berbeda menurut halaman</b>'
                '<small>Dashboard: BPS 2026 · analisis lama: dataset manual sebagai arsip</small></div></div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="portal-filter-source"><span>✓</span><div><b>Sumber: BPS Jawa Barat 2026</b>'
                f'<small>{data["kab_kota"].nunique()} kabupaten/kota · Data {min(all_years)}–{max(all_years)}'
                f' · Diperbarui {get_dataset_file_update()}</small></div></div>',
                unsafe_allow_html=True,
            )
    if page == "Indikator Pembangunan":
        analysis_control_columns = page_filter.columns([1.25, .85, 2], gap="medium")
        with analysis_control_columns[0]:
            selected_indicator = st.selectbox(
                "Indikator", ["IPM", "PDRB per Kapita", "Kemiskinan", "Penduduk"],
                key="sidebar_indicator",
            )
else:
    selected_scope = st.session_state.get("portal_scope_value", scope_options[0])
    if selected_scope not in scope_options:
        selected_scope = scope_options[0]
    selected_year = st.session_state.get("portal_year_value", all_years[-1])
    if selected_year not in all_years:
        selected_year = all_years[-1]


if selected_scope == "Seluruh Jawa Barat":
    scoped_data = data
    scope_title = "Jawa Barat"
    scope_caption = "Rata-rata kabupaten/kota · total penduduk provinsi"
else:
    scoped_data = data[data["kab_kota"] == selected_scope]
    scope_title = selected_scope
    scope_caption = f"Kabupaten/kota · {selected_scope}"

series = regional_series(scoped_data)
current_year_data = data[data["tahun"] == selected_year].copy()
current_scope_data = current_year_data if selected_scope == "Seluruh Jawa Barat" else current_year_data[current_year_data["kab_kota"] == selected_scope]
if current_scope_data.empty:
    st.error(f"Data {scope_title} untuk tahun {selected_year} tidak tersedia.")
    st.stop()

current = summarize(current_scope_data)
previous_rows = series[series["tahun"] == selected_year - 1]
previous = previous_rows.iloc[0] if not previous_rows.empty else None
current_province = current_year_data
province_count = current_province["kab_kota"].nunique()
series_to_year = series[series["tahun"] <= selected_year]

page_heading = {
    "Dashboard": "Jawa Barat dalam Angka",
    "Profil Wilayah": "Profil Kabupaten dan Kota",
    "Sejarah Jawa Barat": "Sejarah",
    "Peringkat Daerah": "Peringkat Daerah",
    "Analisis Klaster": "Pengelompokan Wilayah",
    "Eksplorasi Data": "Eksplorasi Data",
    "Regresi Linear": "Regresi Linear",
    "Analisis Runtun Waktu": "Runtun Waktu",
    "Indikator Pembangunan": f"Indikator {selected_indicator}",
    "Laporan & Ekspor": "Laporan & Ekspor",
    "Data Statistik": "Tabel Statistik",
    "Data BPS resmi": "Data Resmi BPS",
    "Validasi Data": "Validasi Data",
    "Informasi Portal": "Tentang Data",
}[page]
page_description = {
    "Dashboard": "Indikator inti bersumber dari publikasi BPS 2026; periode peta dan peringkat mengikuti ketersediaan tiap tabel.",
    "Profil Wilayah": "Daftar seluruh kabupaten/kota dan ringkasan indikator pada tahun pilihan.",
    "Sejarah Jawa Barat": "Menelusuri tonggak pembentukan provinsi dan peristiwa penting di Bandung.",
    "Peringkat Daerah": "Bandingkan urutan dan persebaran wilayah berdasarkan indikator.",
    "Analisis Klaster": "Lihat kelompok kabupaten/kota yang memiliki pola indikator pembangunan serupa.",
    "Eksplorasi Data": "Telusuri distribusi, karakteristik, dan hubungan antarindikator untuk tahun pilihan.",
    "Regresi Linear": "Uji model regresi pada data kabupaten/kota dan evaluasi kecocokannya.",
    "Analisis Runtun Waktu": "Amati tren tahunan tanpa memaksakan pola musiman atau ramalan yang belum didukung data.",
    "Indikator Pembangunan": "Jelajahi tren dan perbandingan wilayah untuk indikator pilihan.",
    "Laporan & Ekspor": "Tinjau, saring, dan unduh data kabupaten/kota sesuai filter aktif.",
    "Data Statistik": "Pilih indikator dan periode untuk meninjau serta mengunduh tabel statistik.",
    "Data BPS resmi": "Jelajahi tabel BPS terverifikasi dengan periode, satuan, dan cakupan masing-masing.",
    "Validasi Data": "Periksa kelengkapan, konsistensi, duplikasi, rentang nilai, dan kecocokan wilayah.",
    "Informasi Portal": "Sumber BPS untuk Dashboard utama, serta cakupan dan status dataset manual arsip pada halaman analisis lama.",
}[page]
hero_landmark_key = (
    PROFILE_LANDMARKS.get(selected_scope, "gedung_sate")
    if page == "Profil Wilayah"
    else PAGE_HERO_LANDMARKS.get(page, "gedung_sate")
)
hero_landmark = LANDMARKS[hero_landmark_key]
hero_image = load_local_image(hero_landmark["filename"])
hero_id = "history-top" if page == "Sejarah Jawa Barat" else "portal-top"
if page == "Sejarah Jawa Barat":
    hero_badges = [
        ("LINIMASA", "1950–2000"),
        ("CATATAN PILIHAN", "4 tonggak sejarah"),
        ("RUJUKAN", "Sumber resmi"),
    ]
elif page == "Data BPS resmi":
    hero_badges = [
        ("SUMBER", "BPS Provinsi Jawa Barat"),
        ("CAKUPAN", "Per tabel · hingga 27 kabupaten/kota"),
        ("PERIODE", "Berbeda menurut indikator"),
    ]
elif page == "Dashboard":
    hero_badges = [
        ("SUMBER", "BPS Jawa Barat · Publikasi 2026"),
        ("CAKUPAN", "27 kabupaten/kota"),
        ("PERIODE", "Mengikuti ketersediaan tiap tabel"),
    ]
elif page == "Informasi Portal":
    hero_badges = [
        ("DASHBOARD", "BPS · publikasi 2026"),
        ("ANALISIS LAMA", "Arsip manual dipertahankan"),
        ("PERIODE", "Berbeda menurut indikator"),
    ]
else:
    hero_badges = [
        ("TAHUN DATA", str(selected_year)),
        ("CAKUPAN", f"{province_count} kabupaten/kota"),
        ("SUMBER", "Sumber: BPS Jawa Barat 2026"),
    ]
hero_title = (
    "Sejarah Jawa Barat"
    if page == "Sejarah Jawa Barat"
    else page_heading
    if page == "Dashboard"
    else f"{page_heading} {scope_title}"
)
hero_breadcrumb = (
    '<nav class="page-hero-breadcrumb" aria-label="Breadcrumb">'
    '<a href="#site-top">Beranda</a><span>/</span>'
    '<span aria-current="page">Sejarah Jawa Barat</span></nav>'
    if page == "Sejarah Jawa Barat"
    else ""
)
with hero_slot:
    PageHero(
        title=hero_title,
        subtitle=page_description,
        badges=hero_badges,
        image=hero_image,
        image_alt=f'{hero_landmark["name"]} di {hero_landmark["location"]}',
        page_id=hero_id,
        breadcrumb=hero_breadcrumb,
    )
if subnav_slot is not None:
    with subnav_slot:
        if primary_section == "Analisis":
            st.radio(
                "Jenis analisis",
                analysis_options,
                horizontal=True,
                label_visibility="collapsed",
                key="analysis_navigation",
                on_change=_sync_analysis_navigation_from_desktop,
            )
        elif primary_section == "Data":
            st.radio(
                "Informasi data",
                data_options,
                horizontal=True,
                label_visibility="collapsed",
                key="data_navigation",
                on_change=_sync_data_navigation_from_desktop,
            )
st.markdown('<div id="page-content"></div>', unsafe_allow_html=True)

ipm_delta = current["ipm"] - previous["ipm"] if previous is not None else None
pdrb_delta = current["pdrb"] - previous["pdrb"] if previous is not None else None
poverty_delta = current["kemiskinan"] - previous["kemiskinan"] if previous is not None else None
population_delta = current["penduduk"] - previous["penduduk"] if previous is not None else None

metric_cards = [
    card("Rata-rata Kemiskinan", f"{number(current['kemiskinan'], 2)}%",
        f"{'▼' if poverty_delta <= 0 else '▲'} {number(abs(poverty_delta), 2)} poin persentase · vs {selected_year - 1}" if poverty_delta is not None else None,
        poverty_delta is None or poverty_delta <= 0, f"Rata-rata · {len(current_scope_data)} wilayah"),
    card("Total Penduduk", f"{number(current['penduduk'] / 1_000_000, 2)} juta jiwa",
        f"{'▲' if population_delta >= 0 else '▼'} {number(abs(population_delta) / 1_000_000, 2)} juta jiwa · vs {selected_year - 1}" if population_delta is not None else None,
        None, f"Total populasi · {len(current_scope_data)} wilayah"),
    card("Rata-rata IPM", number(current["ipm"], 2),
        f"{'▲' if ipm_delta >= 0 else '▼'} {number(abs(ipm_delta), 2)} poin · vs {selected_year - 1}" if ipm_delta is not None else None,
        ipm_delta is None or ipm_delta >= 0, f"Rata-rata · {len(current_scope_data)} wilayah"),
    card("PDRB per Kapita", f"Rp {number(current['pdrb'])} ribu",
        f"{'▲' if pdrb_delta >= 0 else '▼'} Rp {number(abs(pdrb_delta))} ribu · vs {selected_year - 1}" if pdrb_delta is not None else None,
        None, f"Rata-rata · ribu rupiah · {len(current_scope_data)} wilayah"),
]
if page == "Dashboard":
    st.markdown(
        '<div class="page-section-heading">'
        '<span class="section-eyebrow">RINGKASAN UTAMA</span>'
        '<div class="section-heading-title-row"><h2>Ringkasan Utama</h2>'
        '<a class="section-action" href="#sumber-dan-metadata-data">'
        'Lihat sumber data <span>→</span></a></div>'
        '<p>Ringkasan indikator inti tahun 2025 dari publikasi BPS; peta, peringkat, dan tren hanya memakai periode yang tersedia.</p></div>',
        unsafe_allow_html=True,
    )
    core_labels = ("PDRB per Kapita", "IPM", "Kemiskinan", "Jumlah penduduk")
    metric_cards = []
    for label in core_labels:
        spec = dashboard_bps_series[label]
        card_rows = spec["data"][
            (spec["data"]["observation_period"].astype(str) == str(selected_year))
            & spec["data"]["value_status"].eq("numeric")
            & spec["data"]["value"].notna()
        ]
        derived_caption = ""
        if selected_scope == "Seluruh Jawa Barat":
            province_rows = card_rows[card_rows["region_type"] == "provinsi"]
            if len(province_rows) == 1:
                card_value = float(province_rows.iloc[0]["value"])
            elif label == "PDRB per Kapita":
                regional_rows = card_rows[
                    card_rows["region_type"].isin(["kabupaten", "kota"])
                ]
                if len(regional_rows) != 27:
                    st.error("Nilai PDRB per kapita untuk ringkasan tidak lengkap.")
                    st.stop()
                card_value = float(regional_rows["value"].mean())
                derived_caption = "Rata-rata 27 kabupaten/kota"
            else:
                st.error(f"Nilai tingkat provinsi tidak tersedia untuk {label}.")
                st.stop()
        else:
            region_rows = card_rows[card_rows["region_name"] == selected_scope]
            if len(region_rows) != 1:
                st.error(f"Nilai BPS {label} untuk {selected_scope}, {selected_year} tidak tersedia.")
                st.stop()
            card_value = float(region_rows.iloc[0]["value"])

        if label == "PDRB per Kapita":
            value_text = f"Rp {number(card_value, spec['precision'])}"
            unit_text = "ribu rupiah"
            status = bps_dashboard_period_status(spec, str(selected_year))
        elif label == "IPM":
            value_text = number(card_value, spec["precision"])
            unit_text = "poin"
            status = "2025 · nilai numerik terverifikasi"
        elif label == "Kemiskinan":
            value_text = number(card_value, spec["precision"])
            unit_text = "%"
            status = "2025 · Susenas"
        else:
            value_text = number(card_value / 1_000_000, 2)
            unit_text = "juta jiwa"
            status = "2025 · proyeksi penduduk"
        if derived_caption:
            status = f"{derived_caption} · {status}"
        value_precision = 2 if derived_caption else spec["precision"]
        metric_cards.append(
            stat_card(
                label,
                (
                    f"Rp {number(card_value, value_precision)}"
                    if label == "PDRB per Kapita"
                    else value_text
                ),
                unit=unit_text,
                source="BPS 2026",
                table_ref=spec["table_metadata"]["table_no"],
                status=status,
                variant="primary" if label == "PDRB per Kapita" else "default",
            )
        )

    st.markdown(
        f'<div class="metrics-grid dashboard-kpis">{"".join(metric_cards)}</div>',
        unsafe_allow_html=True,
    )

    dashboard_map, dashboard_trend = st.columns([1.65, 1], gap="large")
    with dashboard_map:
        map_label = st.selectbox(
            "Indikator peta dan peringkat",
            list(dashboard_bps_series),
            key="dashboard_bps_map_indicator",
        )
        map_series = dashboard_bps_series[map_label]
        period_options = map_series["eligible_periods"]
        saved_map_period = st.session_state.get("dashboard_bps_map_period")
        if saved_map_period not in period_options:
            st.session_state["dashboard_bps_map_period"] = period_options[-1]
        selected_map_period = st.selectbox(
            "Periode peta dan peringkat",
            period_options,
            format_func=lambda period: (
                f"{period} · {bps_dashboard_period_status(map_series, period)}"
            ),
            key="dashboard_bps_map_period",
        )
        map_data = map_series["data"][
            (map_series["data"]["observation_period"].astype(str) == str(selected_map_period))
            & map_series["data"]["region_type"].isin(["kabupaten", "kota"])
            & map_series["data"]["value_status"].eq("numeric")
            & map_series["data"]["value"].notna()
        ].copy()
        map_ready = False
        if (
            len(map_data) != 27
            or set(map_data["region_name"].astype(str)) != set(locations)
        ):
            st.info("Periode ini tidak memiliki 27 nilai numerik terverifikasi; peta dan peringkat disembunyikan.")
        else:
            map_data = map_data.rename(
                columns={"region_name": "kab_kota", "value": "bps"}
            )
            map_ready = True
            section_title(
                "Sebaran Kabupaten dan Kota",
                f"{len(map_data)} wilayah · {selected_map_period}",
            )
            render_region_map(
                map_data,
                "bps",
                map_series["map_title"],
                key="dashboard_bps_region_map",
                height=470,
                decimals=map_series["precision"],
            )
            st.markdown(
                '<div class="map-note"><span class="map-legend-swatch"></span>'
                'Peta hanya menampilkan 27 nilai numerik yang lolos pemeriksaan cakupan.</div>',
                unsafe_allow_html=True,
            )

    with dashboard_trend:
        trend_label = st.selectbox(
            "Indikator tren",
            list(dashboard_bps_series),
            key="dashboard_bps_trend_indicator",
        )
        trend_series = dashboard_bps_series[trend_label]
        trend_rows = trend_series["data"][
            trend_series["data"]["observation_period"].astype(str).isin(
                trend_series["eligible_periods"]
            )
            & trend_series["data"]["value_status"].eq("numeric")
            & trend_series["data"]["value"].notna()
        ].copy()
        trend_caption = ""
        if selected_scope == "Seluruh Jawa Barat":
            province_rows = trend_rows[trend_rows["region_type"] == "provinsi"]
            if not province_rows.empty:
                trend_rows = province_rows
            else:
                regional_rows = trend_rows[
                    trend_rows["region_type"].isin(["kabupaten", "kota"])
                ]
                trend_rows = (
                    regional_rows.groupby("observation_period", as_index=False)["value"]
                    .mean()
                )
                trend_caption = "Rata-rata kabupaten/kota; bukan angka agregat resmi provinsi."
        else:
            trend_rows = trend_rows[trend_rows["region_name"] == selected_scope]
        trend_rows = trend_rows.sort_values("observation_period")
        section_title(
            f"Perubahan · {scope_title}",
            f"{len(trend_rows)} periode tersedia · {trend_series['unit']}",
        )
        if trend_rows.empty:
            st.info("Tidak ada observasi numerik terverifikasi untuk tren pada cakupan ini.")
        else:
            trend_values = trend_rows["value"].astype(float)
            trend_fig = go.Figure(go.Scatter(
                x=trend_rows["observation_period"],
                y=trend_values,
                mode="lines+markers+text",
                line=dict(color="#1C5140", width=2.5),
                marker=dict(
                    size=[7] * (len(trend_values) - 1) + [10],
                    color=["#1C5140"] * (len(trend_values) - 1) + ["#C6A15B"],
                    line=dict(color="#ffffff", width=1.5),
                ),
                text=trend_values.map(
                    lambda value: number(value, trend_series["precision"])
                ),
                textposition="top center",
                textfont=dict(size=10, color="#405247"),
                hovertemplate=(
                    f"%{{x}}<br>{html.escape(trend_label)}: "
                    f"%{{y:,.{trend_series['precision']}f}} "
                    f"{html.escape(trend_series['unit'])}<extra></extra>"
                ),
            ))
            trend_fig.update_layout(
                font=dict(color="#0B3B2E"),
                xaxis=dict(
                    title=dict(text="Periode observasi", font=dict(size=12, color="#0B3B2E")),
                    tickfont=dict(size=12, color="#0B3B2E"),
                ),
                yaxis=dict(
                    title=dict(
                        text=f"{trend_label} ({trend_series['unit']})",
                        font=dict(size=12, color="#0B3B2E"),
                    ),
                    tickfont=dict(size=12, color="#0B3B2E"),
                ),
            )
            chart(trend_fig, 300)
            if len(trend_values) > 1:
                difference = float(trend_values.iloc[-1] - trend_values.iloc[0])
                st.markdown(
                    f'<div class="trend-summary"><span>Perubahan antarperiode tersedia</span>'
                    f'<b class="neutral">{"−" if difference < 0 else "+"}'
                    f'{number(abs(difference), trend_series["precision"])} '
                    f'{html.escape(trend_series["unit"])}</b>'
                    f'<small>{number(trend_values.iloc[0], trend_series["precision"])} → '
                    f'{number(trend_values.iloc[-1], trend_series["precision"])}</small></div>',
                    unsafe_allow_html=True,
                )
            if trend_caption:
                st.caption(trend_caption)

    if map_ready:
        ranking_column, summary_column = st.columns([1.35, 1], gap="large")
        with ranking_column:
            section_title(
                f"{map_label} · {selected_map_period}",
                "Lima nilai tertinggi dari 27 wilayah",
            )
            ranked = map_data.sort_values("bps").tail(5).sort_values("bps")
            ranked_values = ranked["bps"].astype(float)
            rank_fig = go.Figure(go.Bar(
                x=ranked["bps"],
                y=ranked["kab_kota"],
                orientation="h",
                marker=dict(
                    color=rank_bar_colors(
                        ranked_values,
                        ranked["kab_kota"],
                        selected_scope if selected_scope != "Seluruh Jawa Barat" else None,
                    ),
                    line=dict(color="#FCFBF7", width=1),
                ),
                text=ranked_values.map(
                    lambda value: number(value, map_series["precision"])
                ),
                textposition="outside",
                textfont=dict(color="#26352D", size=11),
                cliponaxis=False,
                hovertemplate=(
                    f"%{{y}}<br>{html.escape(map_label)}: "
                    f"%{{x:,.{map_series['precision']}f}} "
                    f"{html.escape(map_series['unit'])}<extra></extra>"
                ),
            ))
            rank_fig.update_layout(
                xaxis_title=map_series["unit"],
                yaxis_title=None,
                xaxis=dict(
                    showgrid=True,
                    gridcolor="#D9DED5",
                    range=[0, float(ranked_values.max()) * 1.24],
                ),
                yaxis=dict(categoryorder="total ascending", tickfont=dict(size=11)),
                bargap=.3,
            )
            chart(rank_fig, 300)
            st.caption(
                "Warna menandai nilai tertinggi (forest), terendah (sage), "
                "dan wilayah terpilih (emas)."
            )

        with summary_column:
            section_title("Rentang Nilai", "Kabupaten/kota · nilai sumber BPS")
            highest = map_data.loc[map_data["bps"].idxmax()]
            lowest = map_data.loc[map_data["bps"].idxmin()]
            mean_value = map_data["bps"].mean()
            precision = map_series["precision"]
            st.markdown(
                f'<div class="range-card"><span class="range-label">Tertinggi</span>'
                f'<b>{html.escape(str(highest["kab_kota"]))}</b>'
                f'<strong>{number(highest["bps"], precision)} {html.escape(map_series["unit"])}</strong></div>'
                f'<div class="range-card"><span class="range-label">Rata-rata 27 wilayah</span>'
                f'<b>Perhitungan dari nilai yang ditampilkan</b>'
                f'<strong>{number(mean_value, max(precision, 2))} {html.escape(map_series["unit"])}</strong></div>'
                f'<div class="range-card"><span class="range-label">Terendah</span>'
                f'<b>{html.escape(str(lowest["kab_kota"]))}</b>'
                f'<strong>{number(lowest["bps"], precision)} {html.escape(map_series["unit"])}</strong></div>',
                unsafe_allow_html=True,
            )

    source_groups, _ = build_bps_dashboard_source_groups(
        dashboard_bps_series,
        dashboard_bps_manifest,
        dashboard_bps_overlap_audit,
    )
    indicator_count = sum(len(group["indicators"]) for group in source_groups)
    section_title(
        "Sumber dan Metadata Data",
        f"{indicator_count} indikator · {len(source_groups)} publikasi",
    )
    for group in source_groups:
        publication_details = " · ".join(
            detail for detail in (
                f"No. publikasi {group['publication_number']}"
                if group["publication_number"] else "",
                f"Rilis {group['release_date']}" if group["release_date"] else "",
            ) if detail
        )
        st.markdown(
            f'<div class="content-card"><h3 style="margin:0 0 4px">'
            f'<a href="{html.escape(group["url"], quote=True)}" target="_blank" '
            f'rel="noopener noreferrer">{html.escape(group["title"])}</a></h3>'
            f'<small>{html.escape(publication_details)}</small></div>',
            unsafe_allow_html=True,
        )
        st.dataframe(
            pd.DataFrame(group["indicators"]),
            hide_index=True,
            width="stretch",
        )

    with st.expander("Catatan metodologi dan status data", expanded=False):
        st.caption(
            "Dataset manual tetap diarsipkan untuk halaman analisis lama; nilainya tidak "
            "digabungkan ke seri BPS Beranda."
        )
        st.caption(
            "Kartu PDRB untuk cakupan seluruh provinsi adalah rata-rata aritmetika "
            "27 kabupaten/kota karena Tabel 13.2.5 tidak memuat baris provinsi; "
            "angka tersebut bukan agregat resmi provinsi."
        )
        for group in source_groups:
            if group["table_notes"]:
                if len(source_groups) > 1:
                    st.markdown(f"**No. publikasi {group['publication_number']}**")
                st.dataframe(
                    pd.DataFrame(group["table_notes"]),
                    hide_index=True,
                    width="stretch",
                )
elif page == "Sejarah Jawa Barat":
    section_title(
        "Perkembangan Indikator dari Waktu ke Waktu",
        "Nilai aktual pada periode data yang tersedia",
    )
    history_controls = FilterBar("history").columns([1.2, 1, 1.3], gap="medium")
    with history_controls[0]:
        history_scope = st.selectbox(
            "Wilayah untuk histori",
            scope_options,
            index=scope_options.index(selected_scope),
            key="history_scope",
        )
    history_indicators = {
        "IPM": ("ipm", "poin", 2),
        "PDRB per Kapita": ("pdrb", "ribu rupiah", 0),
        "Kemiskinan": ("kemiskinan", "%", 2),
        "Penduduk": ("penduduk", "jiwa", 0),
    }
    with history_controls[1]:
        history_indicator = st.selectbox(
            "Indikator histori",
            list(history_indicators),
            key="history_indicator",
        )
    with history_controls[2]:
        history_year_range = st.slider(
            "Periode histori",
            min_value=int(min(all_years)),
            max_value=int(max(all_years)),
            value=(int(min(all_years)), int(max(all_years))),
            step=1,
            key="history_year_range",
        )
    history_column, history_unit, history_precision = history_indicators[history_indicator]
    history_data = data[
        data["tahun"].between(history_year_range[0], history_year_range[1])
    ].copy()
    if history_scope != "Seluruh Jawa Barat":
        history_data = history_data[history_data["kab_kota"] == history_scope]
    if history_scope == "Seluruh Jawa Barat":
        history_series = history_data.groupby("tahun", as_index=False).agg(
            nilai=(history_column, "sum" if history_column == "penduduk" else "mean")
        )
    else:
        history_series = history_data[["tahun", history_column]].rename(
            columns={history_column: "nilai"}
        )
    history_values = history_series["nilai"].astype(float)
    if history_column == "penduduk":
        history_values = history_values / 1_000_000
        history_unit = "juta jiwa"
    history_figure = go.Figure(go.Scatter(
        x=history_series["tahun"],
        y=history_values,
        mode="lines+markers+text",
        line=dict(color=INDICATOR_LINE_COLORS[history_column], width=2.5),
        marker=dict(size=9, color="#C6A15B", line=dict(color="#FCFBF7", width=1)),
        text=history_values.map(lambda value: number(value, history_precision)),
        textposition="top center",
        hovertemplate=f"Tahun %{{x}}<br>{history_indicator}: %{{y:,.{history_precision}f}} {history_unit}<extra></extra>",
    ))
    format_year_axis(history_figure, history_series["tahun"])
    history_figure.update_layout(yaxis_title=f"{history_indicator} ({history_unit})")
    chart(history_figure, 340)
    if len(history_series) > 1:
        first_history = history_values.iloc[0]
        last_history = history_values.iloc[-1]
        history_delta = last_history - first_history
        history_direction = (
            "meningkat" if history_delta > 0
            else "menurun" if history_delta < 0
            else "tidak berubah"
        )
        st.markdown(
            f'<div class="chart-summary"><b>{html.escape(history_indicator)} {history_direction}</b>'
            f'<span>{history_scope}: {number(first_history, history_precision)} → '
            f'{number(last_history, history_precision)} {html.escape(history_unit)}</span>'
            f'<span>Perubahan bersih: {"+" if history_delta >= 0 else "−"}'
            f'{number(abs(history_delta), history_precision)} {html.escape(history_unit)}</span>'
            f'<span>{int(history_series.iloc[0]["tahun"])}–{int(history_series.iloc[-1]["tahun"])}</span></div>',
            unsafe_allow_html=True,
        )

    st.markdown(
        '<section class="history-timeline-section" id="history-timeline">'
        '<div class="history-section-heading"><div><h2>Titik-titik yang mengubah arah.</h2></div>'
        '<p>Empat momen pilihan dari perjalanan pemerintahan dan peran Jawa Barat di panggung internasional.</p></div>',
        unsafe_allow_html=True,
    )
    history_events = [
        (
            "1950",
            "Provinsi Jawa Barat dibentuk",
            "Undang-Undang Nomor 11 Tahun 1950 menjadi dasar hukum pembentukan Propinsi Djawa Barat.",
            "UU No. 11 Tahun 1950 · peraturan.go.id",
            "https://peraturan.go.id/id/uu-no-11-tahun-1950",
        ),
        (
            "18–24 April 1955",
            "Bandung menjadi tuan rumah Konferensi Asia-Afrika",
            "Pertemuan bersejarah ini mempertemukan negara-negara Asia dan Afrika. Semangatnya melahirkan "
            "Dasasila Bandung dan menjadi bagian penting diplomasi Indonesia.",
            "Museum Konferensi Asia-Afrika · Kementerian Luar Negeri",
            "https://mkaa.kemlu.go.id/halaman/Tentang-Museum-KAA",
        ),
        (
            "24 April 1980",
            "Museum Konferensi Asia-Afrika diresmikan",
            "Museum di Gedung Merdeka, Bandung, diresmikan untuk mengabadikan konferensi dan semangat kerja sama Asia-Afrika.",
            "Profil Museum KAA · Kementerian Luar Negeri",
            "https://mkaa.kemlu.go.id/halaman/Tentang-Museum-KAA",
        ),
        (
            "17 Oktober 2000",
            "Provinsi Banten dibentuk",
            "Undang-Undang Nomor 23 Tahun 2000 menetapkan pembentukan Provinsi Banten, yang sebelumnya merupakan "
            "bagian dari wilayah Jawa Barat.",
            "UU No. 23 Tahun 2000 · peraturan.go.id",
            "https://peraturan.go.id/id/uu-no-23-tahun-2000",
        ),
    ]
    st.markdown(
        '<div class="history-events">' + "".join(
            '<article class="history-milestone">'
            f'<div class="history-milestone-top"><span>{html.escape(year)}</span><i></i></div>'
            f'<h3>{html.escape(title)}</h3>'
            f'<p>{html.escape(description)}</p>'
            f'<a href="{html.escape(source_url, quote=True)}" target="_blank" rel="noopener noreferrer">'
            f'{html.escape(source_label)}</a>'
            '</article>'
            for year, title, description, source_label, source_url in history_events
        ) + '</div>',
        unsafe_allow_html=True,
    )
    st.markdown('</section>', unsafe_allow_html=True)

    history_context = history_events[1]
    st.markdown(
        '<aside class="history-pullquote">'
        '<span>CATATAN · 1955</span>'
        f'<p>{html.escape(history_context[2])}</p>'
        f'<a href="{html.escape(history_context[4], quote=True)}" target="_blank" '
        f'rel="noopener noreferrer">Rujukan: {html.escape(history_context[3])}</a>'
        '</aside>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<section class="history-gallery-section"><div class="history-section-heading history-gallery-heading">'
        '<div><h2>Cerita hidup di tempatnya.</h2></div>'
        '<p>Bangunan, monumen, dan lanskap menyimpan ingatan yang tak selalu tertulis di dalam buku.</p></div>',
        unsafe_allow_html=True,
    )
    history_gallery = ["monumen_perjuangan", "keraton_kasepuhan", "gedung_sate"]
    st.markdown(
        '<div class="history-gallery">' + "".join(
            (
                f'<figure class="history-place"><img src="data:image/webp;base64,{load_local_image(LANDMARKS[key]["filename"])}" '
                f'alt="{html.escape(LANDMARKS[key]["name"])} di {html.escape(LANDMARKS[key]["location"])}">'
                f'<figcaption><span class="history-place-number">{index:02d}</span>'
                f'<b>{html.escape(LANDMARKS[key]["name"])}</b>'
                f'<span>{html.escape(LANDMARKS[key]["location"])}</span></figcaption></figure>'
            )
            for index, key in enumerate(history_gallery, start=1)
        ) + '</div></section>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="history-footnote"><span>CATATAN EDITORIAL</span>'
        '<p>Linimasa ini merupakan pengantar, bukan sejarah lengkap. Setiap peristiwa ditautkan ke sumber resmi '
        'agar kamu bisa menelusuri kisahnya lebih jauh.</p><a href="#history-top">Kembali ke atas</a></div>',
        unsafe_allow_html=True,
    )

elif page == "Profil Wilayah":
    region_count = current_province["kab_kota"].nunique()
    regency_count = int((~current_province["kab_kota"].str.startswith("Kota ")).sum())
    city_count = int(current_province["kab_kota"].str.startswith("Kota ").sum())
    st.markdown(
        '<div class="profile-intro"><h2>Kenali Kabupaten dan Kota melalui Indikator Terpilih</h2>'
        '<p>Gunakan filter tahun untuk membandingkan profil wilayah. Tabel merangkum IPM, PDRB per Kapita, '
        'kemiskinan, dan jumlah penduduk sesuai dataset yang tersedia.</p></div>',
        unsafe_allow_html=True,
    )
    profile_stats = st.columns(4, gap="medium")
    profile_cards = [
        (str(region_count), "Kabupaten / kota", f"Cakupan wilayah · {selected_year}"),
        (str(regency_count), "Kabupaten", "Data daerah kabupaten"),
        (str(city_count), "Kota", "Data daerah kota"),
        (f"{all_years[0]}–{all_years[-1]}", "Periode data", f"{len(all_years)} tahun tersedia"),
    ]
    for column, (value, label, caption) in zip(profile_stats, profile_cards):
        with column:
            st.markdown(
                f'<div class="profile-stat"><strong>{html.escape(value)}</strong>'
                f'<b>{html.escape(label)}</b><small>{html.escape(caption)}</small></div>',
                unsafe_allow_html=True,
            )

    profile_left, profile_right = st.columns([1.35, 1], gap="large")
    with profile_left:
        section_title("PDRB per Kapita dan IPM", f"Warna menunjukkan kemiskinan · {selected_year}")
        profile_scatter = go.Figure()
        hover_fields = current_province[["kab_kota", "kemiskinan", "penduduk"]].to_numpy()
        profile_scatter.add_trace(go.Scatter(
            x=current_province["pdrb"],
            y=current_province["ipm"],
            mode="markers",
            name="Kabupaten/kota",
            customdata=hover_fields,
            marker=dict(
                size=11,
                color=current_province["kemiskinan"],
                colorscale=plotly_indicator_scale("kemiskinan"),
                cmin=float(current_province["kemiskinan"].min()),
                cmax=float(current_province["kemiskinan"].max()),
                line=dict(color="#fff", width=1),
                colorbar=dict(title="Kemiskinan (%)", thickness=12, tickfont=dict(size=10)),
            ),
            hovertemplate=(
                "%{customdata[0]}<br>PDRB per Kapita: Rp %{x:,.0f} ribu<br>IPM: %{y:.2f}"
                "<br>Kemiskinan: %{customdata[1]:.2f}%<br>Penduduk: %{customdata[2]:,.0f}"
                "<extra></extra>"
            ),
        ))
        if selected_scope != "Seluruh Jawa Barat":
            focus = current_province[current_province["kab_kota"] == selected_scope]
            profile_scatter.add_trace(go.Scatter(
                x=focus["pdrb"], y=focus["ipm"], mode="markers+text", name="Wilayah dipilih",
                text=focus["kab_kota"], textposition="top center",
                marker=dict(size=19, color="#C6A15B", line=dict(color="#FCFBF7", width=2)),
                hovertemplate=("%{text}<br>PDRB per Kapita: Rp %{x:,.0f} ribu"
                               "<br>IPM: %{y:.2f}<extra></extra>"),
            ))
        profile_scatter.update_layout(
            xaxis_title="PDRB per Kapita (ribu rupiah)",
            yaxis_title="Indeks Pembangunan Manusia (IPM)",
            showlegend=selected_scope != "Seluruh Jawa Barat",
            legend=dict(orientation="h", y=-.2),
        )
        chart(profile_scatter, 365)

    with profile_right:
        section_title("Capaian Wilayah", f"Jawa Barat · {selected_year}")
        top_ipm_row = current_province.loc[current_province["ipm"].idxmax()]
        low_poverty_row = current_province.loc[current_province["kemiskinan"].idxmin()]
        top_pdrb_row = current_province.loc[current_province["pdrb"].idxmax()]
        top_population_row = current_province.loc[current_province["penduduk"].idxmax()]
        st.markdown(
            f'<div class="profile-highlights">'
            f'<div><span>IPM Tertinggi</span><b>{html.escape(str(top_ipm_row["kab_kota"]))}</b>'
            f'<strong>{number(top_ipm_row["ipm"], 2)}</strong></div>'
            f'<div><span>Kemiskinan Terendah</span><b>{html.escape(str(low_poverty_row["kab_kota"]))}</b>'
            f'<strong>{number(low_poverty_row["kemiskinan"], 2)}%</strong></div>'
            f'<div><span>PDRB per Kapita Tertinggi</span><b>{html.escape(str(top_pdrb_row["kab_kota"]))}</b>'
            f'<strong>Rp {number(top_pdrb_row["pdrb"])} ribu</strong></div>'
            f'<div><span>Penduduk Terbanyak</span><b>{html.escape(str(top_population_row["kab_kota"]))}</b>'
            f'<strong>{number(top_population_row["penduduk"] / 1e6, 2)} juta jiwa</strong></div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        if selected_scope != "Seluruh Jawa Barat":
            region_row = current_scope_data.iloc[0]
            ipm_position = location_rank(current_province, "ipm", selected_scope, ascending=False)
            poverty_position = location_rank(current_province, "kemiskinan", selected_scope, ascending=True)
            st.markdown(
                f'<div class="profile-comparison"><b>{html.escape(selected_scope)} dalam konteks provinsi</b>'
                f'<span>IPM peringkat #{ipm_position} dari {province_count} wilayah</span>'
                f'<span>Kemiskinan peringkat #{poverty_position} (terendah = #1)</span>'
                f'<span>Penduduk {number(region_row["penduduk"] / 1e6, 2)} juta jiwa</span></div>',
                unsafe_allow_html=True,
            )

    profile_table = current_province[["kab_kota", "ipm", "pdrb", "kemiskinan", "penduduk"]].copy()
    profile_table.insert(1, "jenis", profile_table["kab_kota"].str.startswith("Kota ").map({True: "Kota", False: "Kabupaten"}))
    profile_table = profile_table.sort_values(["jenis", "kab_kota"])
    profile_table.columns = ["Kabupaten / Kota", "Jenis", "IPM", "PDRB per Kapita (ribu rupiah)", "Kemiskinan (%)", "Penduduk"]
    st.dataframe(
        profile_table, width="stretch", hide_index=True, height=610,
        column_config={
            "IPM": st.column_config.NumberColumn(format="localized"),
            "PDRB per Kapita (ribu rupiah)": st.column_config.NumberColumn(format="localized"),
            "Kemiskinan (%)": st.column_config.NumberColumn(format="localized"),
            "Penduduk": st.column_config.NumberColumn(format="localized"),
        },
    )
    st.caption(
        f"Menampilkan {region_count} wilayah untuk tahun {selected_year}. "
        "Sumber aktif: data manual lokal; atribusi BPS belum terverifikasi."
    )

elif page == "Eksplorasi Data":
    indicator_options = {
        "IPM": ("ipm", "poin", 2),
        "PDRB per Kapita": ("pdrb", "ribu rupiah", 0),
        "Kemiskinan": ("kemiskinan", "%", 2),
        "Penduduk": ("penduduk", "jiwa", 0),
    }
    eda_controls = FilterBar("eda").columns(3, gap="medium")
    with eda_controls[0]:
        eda_indicator = st.selectbox(
            "Indikator distribusi",
            list(indicator_options),
            key="eda_indicator",
        )
    with eda_controls[1]:
        relation_x_label = st.selectbox(
            "Variabel X",
            list(indicator_options),
            index=1,
            key="eda_relation_x",
        )
    with eda_controls[2]:
        relation_y_label = st.selectbox(
            "Variabel Y",
            list(indicator_options),
            key="eda_relation_y",
        )

    eda_column, eda_unit, eda_precision = indicator_options[eda_indicator]
    eda_values = current_province[eda_column].astype(float)
    if eda_column == "penduduk":
        eda_values = eda_values / 1_000_000
        eda_unit = "juta jiwa"
    eda_summary = pd.DataFrame({
        "Statistik": ["Jumlah wilayah", "Rata-rata", "Median", "Simpangan baku", "Kuartil 1", "Kuartil 3"],
        "Nilai": [
            f"{len(eda_values)}",
            number(eda_values.mean(), eda_precision),
            number(eda_values.median(), eda_precision),
            number(eda_values.std(), eda_precision),
            number(eda_values.quantile(.25), eda_precision),
            number(eda_values.quantile(.75), eda_precision),
        ],
    })
    eda_stats, eda_distribution = st.columns([.8, 1.2], gap="large")
    with eda_stats:
        section_title(f"Ringkasan {eda_indicator}", f"{selected_year} · {eda_unit}")
        st.dataframe(eda_summary, hide_index=True, width="stretch")
    with eda_distribution:
        section_title(f"Distribusi {eda_indicator}", "27 kabupaten/kota")
        eda_mean = float(eda_values.mean())
        eda_median = float(eda_values.median())
        distribution = go.Figure(go.Histogram(
            x=eda_values,
            nbinsx=10,
            marker_color=INDICATOR_LINE_COLORS[eda_column],
            marker_line_color="#ffffff",
            marker_line_width=1,
            hovertemplate=f"{eda_indicator}: %{{x:,.{eda_precision}f}} {eda_unit}<br>Jumlah: %{{y}}<extra></extra>",
        ))
        distribution.update_layout(
            xaxis_title=f"{eda_indicator} ({eda_unit})",
            yaxis_title="Jumlah wilayah",
            bargap=.08,
        )
        distribution.add_vline(
            x=eda_mean,
            line_color="#C6A15B",
            line_dash="dash",
            line_width=2,
            annotation_text="Rata-rata",
            annotation_position="top",
            annotation_font_color="#26352D",
        )
        distribution.add_vline(
            x=eda_median,
            line_color="#123F32",
            line_dash="dot",
            line_width=2,
            annotation_text="Median",
            annotation_position="top left",
            annotation_font_color="#123F32",
        )
        chart(distribution, 280)
        st.caption(
            f"Rata-rata {number(eda_mean, eda_precision)} · "
            f"median {number(eda_median, eda_precision)} {eda_unit}. "
            "Garis menandai kedua ukuran pemusatan."
        )

    eda_ranking, eda_relationship = st.columns([1.1, 1], gap="large")
    with eda_ranking:
        section_title(f"Perbandingan Wilayah · {eda_indicator}", str(selected_year))
        eda_ranked = current_province.sort_values(
            eda_column, ascending=True, kind="mergesort"
        )
        rank_values = eda_ranked[eda_column].astype(float)
        if eda_column == "penduduk":
            rank_values = rank_values / 1_000_000
        rank_minimum = float(rank_values.min())
        rank_maximum = float(rank_values.max())
        rank_colors = [
            "#C6A15B"
            if name == selected_scope and selected_scope != "Seluruh Jawa Barat"
            else "#A9BBA3" if value == rank_minimum
            else "#123F32" if value == rank_maximum
            else "#64836B"
            for name, value in zip(eda_ranked["kab_kota"], rank_values)
        ]
        eda_rank_figure = go.Figure(go.Bar(
            x=rank_values,
            y=eda_ranked["kab_kota"],
            orientation="h",
            marker_color=rank_colors,
            text=rank_values.map(lambda value: number(value, eda_precision)),
            textposition="outside",
            textfont=dict(color="#26352D", size=10),
            cliponaxis=False,
            hovertemplate=(
                "%{y}<br>" + html.escape(eda_indicator) + ": "
                + f"%{{x:,.{eda_precision}f}} {html.escape(eda_unit)}<extra></extra>"
            ),
        ))
        eda_rank_figure.update_layout(
            xaxis_title=f"{eda_indicator} ({eda_unit})",
            yaxis_title=None,
            xaxis=dict(
                showgrid=True,
                gridcolor="#D9DED5",
                range=[0, rank_maximum * 1.18],
            ),
            yaxis=dict(categoryorder="total ascending", tickfont=dict(size=10)),
            bargap=.2,
        )
        chart(eda_rank_figure, 560)
    with eda_relationship:
        section_title(
            f"Hubungan {relation_x_label} dan {relation_y_label}",
            f"Pearson · {selected_year}",
        )
        relation_x = indicator_options[relation_x_label][0]
        relation_y = indicator_options[relation_y_label][0]
        if relation_x == relation_y:
            st.info("Pilih dua indikator yang berbeda untuk melihat hubungan antarvariabel.")
        else:
            relation_frame = current_province[["kab_kota", relation_x, relation_y]].dropna()
            x_values = relation_frame[relation_x].to_numpy(dtype=float)
            y_values = relation_frame[relation_y].to_numpy(dtype=float)
            if len(relation_frame) < 3 or np.std(x_values) == 0 or np.std(y_values) == 0:
                st.info("Data yang tersedia belum cukup bervariasi untuk menghitung korelasi.")
            else:
                correlation, correlation_p = pearsonr(x_values, y_values)
                relation_figure = go.Figure(go.Scatter(
                    x=x_values,
                    y=y_values,
                    mode="markers",
                    name="Kabupaten/kota",
                    customdata=relation_frame["kab_kota"],
                    marker=dict(
                        size=10,
                        color=INDICATOR_LINE_COLORS[relation_x],
                        line=dict(color="#ffffff", width=1),
                    ),
                    hovertemplate=(
                        "%{customdata}<br>"
                        + html.escape(relation_x_label) + ": %{x:,.2f} "
                        + html.escape(indicator_options[relation_x_label][1]) + "<br>"
                        + html.escape(relation_y_label) + ": %{y:,.2f} "
                        + html.escape(indicator_options[relation_y_label][1])
                        + "<extra></extra>"
                    ),
                ))
                slope, intercept = np.polyfit(x_values, y_values, 1)
                regression_x = np.array([x_values.min(), x_values.max()])
                regression_y = slope * regression_x + intercept
                relation_figure.add_trace(go.Scatter(
                    x=regression_x,
                    y=regression_y,
                    mode="lines",
                    name="Kecenderungan linear (visual)",
                    line=dict(color="#C6A15B", width=2, dash="dash"),
                    hovertemplate="Garis kecenderungan linear<extra></extra>",
                ))
                relation_figure.update_layout(
                    xaxis_title=f"{relation_x_label} ({indicator_options[relation_x_label][1]})",
                    yaxis_title=f"{relation_y_label} ({indicator_options[relation_y_label][1]})",
                    legend=dict(orientation="h", y=-.2),
                )
                chart(relation_figure, 430)
                direction = "positif" if correlation > 0 else "negatif" if correlation < 0 else "tidak tampak"
                st.markdown(
                    f'<div class="callout"><span class="callout-symbol">↔</span><div>'
                    f'<b>Korelasi Pearson {direction}: r = {number(correlation, 3)}</b>'
                    f'<p>p-value = {html.escape(probability_label(correlation_p))} · n = {len(relation_frame)} wilayah. '
                    "Korelasi menggambarkan asosiasi, bukan hubungan sebab-akibat.</p></div></div>",
                    unsafe_allow_html=True,
                )

    eda_min = current_province.loc[current_province[eda_column].idxmin()]
    eda_max = current_province.loc[current_province[eda_column].idxmax()]
    st.markdown(
        f'<div class="chart-summary"><b>Insight distribusi</b>'
        f'<span>Terendah: {html.escape(str(eda_min["kab_kota"]))} '
        f'({number(eda_min[eda_column] / 1_000_000 if eda_column == "penduduk" else eda_min[eda_column], eda_precision)} {html.escape(eda_unit)})</span>'
        f'<span>Tertinggi: {html.escape(str(eda_max["kab_kota"]))} '
        f'({number(eda_max[eda_column] / 1_000_000 if eda_column == "penduduk" else eda_max[eda_column], eda_precision)} {html.escape(eda_unit)})</span>'
        f'<span>Rentang: {number((eda_max[eda_column] - eda_min[eda_column]) / 1_000_000 if eda_column == "penduduk" else eda_max[eda_column] - eda_min[eda_column], eda_precision)} {html.escape(eda_unit)}</span>'
        '</div>',
        unsafe_allow_html=True,
    )

elif page == "Regresi Linear":
    regression_indicators = {
        "IPM": ("ipm", "poin"),
        "PDRB per Kapita": ("pdrb", "ribu rupiah"),
        "Kemiskinan": ("kemiskinan", "%"),
        "Penduduk": ("penduduk", "jiwa"),
    }
    regression_columns = FilterBar("regression").columns([1, 1.2, 1.5], gap="medium")
    with regression_columns[0]:
        response_label = st.selectbox(
            "Variabel respons (Y)",
            list(regression_indicators),
            key="regression_response",
        )
    predictor_labels = [
        label for label in regression_indicators if label != response_label
    ]
    with regression_columns[1]:
        selected_predictor_labels = st.multiselect(
            "Variabel prediktor (X)",
            predictor_labels,
            default=[
                label for label in ("PDRB per Kapita", "Kemiskinan")
                if label in predictor_labels
            ],
            key="regression_predictors",
        )
    if not selected_predictor_labels:
        st.info("Pilih setidaknya satu prediktor untuk membentuk model.")
    else:
        with regression_columns[2]:
            scatter_label = st.selectbox(
                "Prediktor untuk visualisasi hubungan",
                selected_predictor_labels,
                key="regression_scatter_predictor",
            )
        response_column = regression_indicators[response_label][0]
        predictor_columns = [
            regression_indicators[label][0]
            for label in selected_predictor_labels
        ]
        try:
            regression = fit_linear_regression(
                current_province,
                response_column,
                predictor_columns,
            )
        except ValueError as error:
            st.warning(str(error))
        else:
            model_metrics = st.columns(4, gap="medium")
            metric_values = [
                ("Observasi", str(regression["observations"]), f"{selected_year} · kabupaten/kota"),
                ("R²", number(regression["r_squared"], 3), "proporsi variasi sampel"),
                ("R² terkoreksi", number(regression["adjusted_r_squared"], 3), "memperhitungkan jumlah prediktor"),
                ("RMSE", number(regression["rmse"], 3), regression_indicators[response_label][1]),
            ]
            for column, (label, value, caption) in zip(model_metrics, metric_values):
                with column:
                    st.markdown(
                        f'<div class="indicator-stat"><span>{html.escape(label)}</span>'
                        f'<strong>{html.escape(value)}</strong><small>{html.escape(caption)}</small></div>',
                        unsafe_allow_html=True,
                    )

            coefficient_frame = pd.DataFrame(regression["coefficients"])
            coefficient_frame["p-value"] = coefficient_frame["p-value"].map(
                probability_label
            )
            section_title(
                f"Estimasi OLS · {response_label}",
                f"{len(selected_predictor_labels)} prediktor · {selected_year}",
            )
            st.dataframe(
                coefficient_frame,
                hide_index=True,
                width="stretch",
                column_config={
                    column: st.column_config.NumberColumn(format="localized")
                    for column in coefficient_frame.columns
                    if column not in {"Variabel", "p-value"}
                },
            )
            prediction_frame = regression["predictions"]
            regression_charts = st.columns(2, gap="large")
            with regression_charts[0]:
                section_title("Nilai Aktual dan Estimasi", f"Respons: {response_label}")
                prediction_figure = go.Figure(go.Scatter(
                    x=prediction_frame["aktual"],
                    y=prediction_frame["estimasi"],
                    mode="markers",
                    customdata=prediction_frame["kab_kota"],
                    marker=dict(size=10, color=INDICATOR_LINE_COLORS[response_column]),
                    hovertemplate="%{customdata}<br>Aktual: %{x:,.2f}<br>Estimasi: %{y:,.2f}<extra></extra>",
                ))
                model_min = min(
                    prediction_frame["aktual"].min(),
                    prediction_frame["estimasi"].min(),
                )
                model_max = max(
                    prediction_frame["aktual"].max(),
                    prediction_frame["estimasi"].max(),
                )
                prediction_figure.add_trace(go.Scatter(
                    x=[model_min, model_max],
                    y=[model_min, model_max],
                    mode="lines",
                    name="Garis kesesuaian",
                    line=dict(color="#85877E", dash="dash"),
                ))
                prediction_figure.update_layout(
                    xaxis_title=f"Aktual ({regression_indicators[response_label][1]})",
                    yaxis_title=f"Estimasi ({regression_indicators[response_label][1]})",
                )
                chart(prediction_figure, 390)
            with regression_charts[1]:
                section_title("Residual terhadap Estimasi", "Diagnostik pola galat")
                residual_figure = go.Figure(go.Scatter(
                    x=prediction_frame["estimasi"],
                    y=prediction_frame["residual"],
                    mode="markers",
                    customdata=prediction_frame["kab_kota"],
                    marker=dict(size=10, color="#C6A15B"),
                    hovertemplate="%{customdata}<br>Estimasi: %{x:,.2f}<br>Residual: %{y:,.2f}<extra></extra>",
                ))
                residual_figure.add_hline(y=0, line_dash="dash", line_color="#85877E")
                residual_figure.update_layout(
                    xaxis_title="Nilai estimasi",
                    yaxis_title="Residual",
                )
                chart(residual_figure, 390)

            significant_predictors = [
                row for row in regression["coefficients"][1:]
                if row["p-value"] < .05
            ]
            model_statement = (
                f"{len(significant_predictors)} dari {len(selected_predictor_labels)} prediktor "
                "memiliki p-value < 0,05 pada model ini."
                if significant_predictors
                else "Tidak ada prediktor dengan p-value < 0,05 pada model ini."
            )
            st.markdown(
                f'<div class="callout"><span class="callout-symbol">∑</span><div>'
                f'<b>Ringkasan model</b><p>Model menjelaskan {number(regression["r_squared"] * 100, 1)}% '
                f'variasi {html.escape(response_label)} pada sampel tahun {selected_year}; '
                f'{model_statement} Uji model keseluruhan p = '
                f'{html.escape(probability_label(regression["model_p_value"]))}. '
                'Koefisien menunjukkan asosiasi kondisional pada prediktor yang dipilih, bukan bukti sebab-akibat. '
                'Evaluasi ini dihitung pada sampel yang sama dengan sampel estimasi.</p></div></div>',
                unsafe_allow_html=True,
            )

elif page == "Analisis Runtun Waktu":
    time_series_options = {
        "IPM": ("ipm", "poin", 2),
        "PDRB per Kapita": ("pdrb", "ribu rupiah", 0),
        "Kemiskinan": ("kemiskinan", "%", 2),
        "Penduduk": ("penduduk", "jiwa", 0),
    }
    selected_ts_label = st.selectbox(
        "Indikator runtun waktu",
        list(time_series_options),
        key="time_series_indicator",
    )
    ts_column, ts_unit, ts_precision = time_series_options[selected_ts_label]
    ts_frame = series_to_year[["tahun", ts_column]].dropna().copy()
    ts_values = ts_frame[ts_column].astype(float)
    if ts_column == "penduduk" and selected_scope == "Seluruh Jawa Barat":
        ts_values = ts_values / 1_000_000
        ts_unit = "juta jiwa"
    ts_frame["nilai_analisis"] = ts_values.to_numpy()
    section_title(
        f"Perkembangan {selected_ts_label} · {scope_title}",
        f"Data tahunan {all_years[0]}–{selected_year}",
    )
    if len(ts_frame) >= 3 and ts_frame["tahun"].nunique() >= 3:
        trend_model = linregress(
            ts_frame["tahun"].astype(float),
            ts_frame["nilai_analisis"].astype(float),
        )
        trend_direction = (
            "meningkat" if trend_model.slope > 0
            else "menurun" if trend_model.slope < 0
            else "relatif datar"
        )
        trend_line = trend_model.intercept + trend_model.slope * ts_frame["tahun"]
        ts_figure = go.Figure()
        ts_figure.add_trace(go.Scatter(
            x=ts_frame["tahun"],
            y=ts_frame["nilai_analisis"],
            mode="lines+markers+text",
            name="Aktual",
            line=dict(color=INDICATOR_LINE_COLORS[ts_column], width=2.5),
            marker=dict(size=9, color="#C6A15B", line=dict(color="#FCFBF7", width=1)),
            text=ts_frame["nilai_analisis"].map(
                lambda value: number(value, ts_precision)
            ),
            textposition="top center",
            hovertemplate=f"Tahun %{{x}}<br>{selected_ts_label}: %{{y:,.{ts_precision}f}} {ts_unit}<extra></extra>",
        ))
        ts_figure.add_trace(go.Scatter(
            x=ts_frame["tahun"],
            y=trend_line,
            mode="lines",
            name="Tren linear deskriptif",
            line=dict(color="#64836B", dash="dash"),
            hovertemplate="Garis tren · %{x}<br>%{y:,.2f}<extra></extra>",
        ))
        format_year_axis(ts_figure, ts_frame["tahun"])
        ts_figure.update_layout(yaxis_title=f"{selected_ts_label} ({ts_unit})")
        chart(ts_figure, 390)

        first_observation = ts_frame.iloc[0]
        last_observation = ts_frame.iloc[-1]
        delta = last_observation["nilai_analisis"] - first_observation["nilai_analisis"]
        annual_change = ts_frame.assign(
            perubahan=ts_frame["nilai_analisis"].diff(),
            perubahan_persen=ts_frame["nilai_analisis"].pct_change() * 100,
        )
        st.markdown(
            f'<div class="callout"><span class="callout-symbol">↗</span><div>'
            f'<b>Tren {trend_direction} sekitar {number(trend_model.slope, ts_precision)} {html.escape(ts_unit)} per tahun</b>'
            f'<p>Perubahan aktual {int(first_observation["tahun"])}–{int(last_observation["tahun"])}: '
            f'{"+" if delta >= 0 else "−"}{number(abs(delta), ts_precision)} {html.escape(ts_unit)}. '
            f'Kemiringan garis deskriptif p = {number(trend_model.pvalue, 4)}; hanya '
            f'{len(ts_frame)} observasi tahunan.</p></div></div>',
            unsafe_allow_html=True,
        )
        annual_change["tahun"] = annual_change["tahun"].astype(int)
        annual_change = annual_change.rename(columns={
            "tahun": "Tahun",
            "nilai_analisis": f"{selected_ts_label} ({ts_unit})",
            "perubahan": "Perubahan tahunan",
            "perubahan_persen": "Perubahan (%)",
        })
        st.dataframe(
            annual_change,
            hide_index=True,
            width="stretch",
            column_config={
                column: st.column_config.NumberColumn(format="localized")
                for column in annual_change.columns
                if column != "Tahun"
            },
        )
        st.caption(
            "Dataset hanya menyediakan satu nilai agregat per tahun. Karena tidak ada "
            "observasi bulanan/kuartalan dan tersedia paling banyak lima tahun, pola "
            "musiman serta peramalan belum dapat dipertanggungjawabkan; garis tren bukan ramalan."
        )
    else:
        st.info(
            "Sedikitnya tiga observasi tahunan diperlukan untuk menampilkan tren deskriptif. "
            "Perluas tahun aktif atau gunakan data wilayah dengan lebih banyak tahun."
        )

elif page == "Peringkat Daerah":
    map_labels = {
        "Kemiskinan": ("kemiskinan", "Kemiskinan (%)", "Nilai rendah berarti persentase penduduk miskin lebih kecil."),
        "IPM": ("ipm", "IPM (poin)", "Nilai tinggi menunjukkan capaian IPM yang lebih tinggi."),
        "PDRB per Kapita": ("pdrb", "PDRB per Kapita (ribu rupiah)", "Angka mengikuti satuan pada dataset sumber."),
        "Penduduk": ("penduduk", "Penduduk (juta jiwa)", "Warna lebih gelap berarti jumlah penduduk lebih besar."),
    }
    map_indicator = st.selectbox("Indikator Peringkat", list(map_labels), key="standalone_map_indicator")
    ranking_direction = st.radio(
        "Urutan Peringkat", ["Tertinggi", "Terendah"], horizontal=True, key="ranking_direction",
    )
    map_column, map_title, map_description = map_labels[map_indicator]
    rank_ascending = ranking_direction == "Terendah"
    map_main, map_side = st.columns([1.65, 1], gap="large")
    with map_main:
        section_title(f"{map_indicator} per Kabupaten dan Kota", f"Jawa Barat · {selected_year}")
        render_region_map(
            current_province,
            map_column,
            map_title,
            key="ranking_region_map",
            height=470,
        )
        st.markdown(f'<div class="map-note"><span class="map-legend-swatch"></span>{html.escape(map_description)}</div>', unsafe_allow_html=True)
    with map_side:
        section_title(f"{map_indicator} · {selected_year}", "Pilih indikator lain di atas peta")
        map_ranking = current_province.sort_values(map_column, ascending=rank_ascending).copy()
        ranking_values = map_ranking[map_column] / 1_000_000 if map_column == "penduduk" else map_ranking[map_column]
        ranking_maximum = float(ranking_values.max())
        ranking_precision = 2 if map_column in {"ipm", "kemiskinan", "penduduk"} else 0
        map_rank_figure = go.Figure(go.Bar(
            x=ranking_values, y=map_ranking["kab_kota"], orientation="h",
            marker=dict(
                color=rank_bar_colors(
                    ranking_values,
                    map_ranking["kab_kota"],
                    selected_scope if selected_scope != "Seluruh Jawa Barat" else None,
                ),
                line=dict(color="#FCFBF7", width=.6),
            ),
            text=ranking_values.map(
                lambda value: number(value, ranking_precision)
            ),
            textposition="outside",
            textfont=dict(color="#26352D", size=9),
            cliponaxis=False,
            hovertemplate=(
                "%{y}<br>" + html.escape(map_indicator) + ": "
                + f"%{{x:,.{ranking_precision}f}} "
                + html.escape("juta jiwa" if map_column == "penduduk" else map_labels[map_indicator][1].split(" (", 1)[-1].rstrip(")"))
                + "<extra></extra>"
            ),
        ))
        map_rank_figure.update_layout(
            xaxis_title="Juta jiwa" if map_column == "penduduk" else map_title,
            yaxis_title=None,
            xaxis=dict(
                showgrid=True,
                gridcolor="#D9DED5",
                range=[0, ranking_maximum * 1.18],
            ),
            yaxis=dict(
                tickfont=dict(size=10),
                categoryorder="total ascending" if rank_ascending else "total descending",
            ),
            bargap=.2,
        )
        chart(map_rank_figure, 470)
    st.markdown(
        f'<div class="ranking-values-heading">Peringkat {ranking_direction} · Nilai Setiap Kabupaten dan Kota</div>',
        unsafe_allow_html=True,
    )
    exact_ranking = current_province[["kab_kota", map_column]].copy()
    exact_ranking.insert(
        0, "Peringkat",
        exact_ranking[map_column].rank(method="min", ascending=rank_ascending).astype(int),
    )
    if map_column == "penduduk":
        exact_ranking[map_column] = exact_ranking[map_column] / 1_000_000
    exact_ranking = exact_ranking.sort_values(
        [map_column, "kab_kota"], ascending=[rank_ascending, True], kind="mergesort"
    ).reset_index(drop=True)
    exact_ranking.columns = ["Peringkat", "Kabupaten / Kota", map_title]
    st.dataframe(
        exact_ranking, width="stretch", hide_index=True, height=440,
        column_config={
            "Peringkat": st.column_config.NumberColumn(format="%d"),
            map_title: st.column_config.NumberColumn(format="localized"),
        },
    )

elif page == "Analisis Klaster":
    section_title("Pengelompokan Kabupaten dan Kota", f"Data tahun {selected_year} · {province_count} wilayah")
    cluster_controls = FilterBar("cluster").columns([1.1, 1, 2.5], gap="medium")
    with cluster_controls[0]:
        cluster_method = st.selectbox("Metode", ["K-means", "Hierarkis"], key="cluster_method")
    with cluster_controls[1]:
        cluster_count = st.slider("Jumlah Klaster", min_value=2, max_value=6, value=3, key="cluster_count")
    with cluster_controls[2]:
        cluster_features_labels = st.multiselect(
            "Variabel Pembentuk Klaster", ["IPM", "PDRB per Kapita", "Kemiskinan", "Penduduk"],
            default=["IPM", "PDRB per Kapita"], key="cluster_features",
        )
    indicator_columns = {"IPM": "ipm", "PDRB per Kapita": "pdrb", "Kemiskinan": "kemiskinan", "Penduduk": "penduduk"}
    cluster_features = [indicator_columns[label] for label in cluster_features_labels]
    if len(cluster_features) < 2:
        st.info("Pilih minimal dua variabel untuk membentuk klaster.")
    else:
        cluster_frame = current_province.copy().reset_index(drop=True)
        values = cluster_frame[cluster_features].to_numpy(dtype=float)
        scales = values.std(axis=0)
        varying_features = scales > 0
        if not varying_features.all():
            constant_features = [
                cluster_features_labels[index]
                for index, varies in enumerate(varying_features)
                if not varies
            ]
            st.warning(
                "Variabel tanpa variasi dikeluarkan dari perhitungan: "
                + ", ".join(constant_features)
            )
            cluster_features = [
                feature for feature, varies in zip(cluster_features, varying_features) if varies
            ]
            cluster_features_labels = [
                label for label, varies in zip(cluster_features_labels, varying_features) if varies
            ]
            values = cluster_frame[cluster_features].to_numpy(dtype=float)
            scales = values.std(axis=0)
        if len(cluster_features) < 2:
            st.info("Pilih minimal dua variabel yang memiliki variasi antarwilayah.")
        else:
            normalized = (values - values.mean(axis=0)) / scales
            distinct_rows = np.unique(normalized, axis=0).shape[0]
            k = min(cluster_count, len(normalized), distinct_rows)
            if k < cluster_count:
                st.caption(
                    f"Jumlah klaster dibatasi menjadi {k} karena hanya ada "
                    f"{distinct_rows} profil indikator yang berbeda."
                )
            if k < 2:
                st.info("Data perlu memiliki setidaknya dua profil indikator yang berbeda.")
            else:
                if cluster_method == "K-means":
                    labels = kmeans_labels(normalized, k)
                else:
                    hierarchy = linkage(pdist(normalized), method="ward")
                    labels = fcluster(hierarchy, k, criterion="maxclust") - 1
                score = silhouette_score(normalized, labels)
                cluster_frame["Klaster"] = [f"Klaster {label + 1}" for label in labels]
                normalized_frame = pd.DataFrame(normalized, columns=cluster_features)
                normalized_frame["Klaster"] = cluster_frame["Klaster"]
                cluster_profile_z = normalized_frame.groupby("Klaster")[cluster_features].mean()
                cluster_summary = cluster_frame.groupby("Klaster", as_index=False).agg(
                    Jumlah=("kab_kota", "count"),
                    IPM=("ipm", "mean"),
                    PDRB=("pdrb", "mean"),
                    Kemiskinan=("kemiskinan", "mean"),
                    Penduduk=("penduduk", "mean"),
                ).round(2)
                cluster_summary["Proporsi (%)"] = (
                    cluster_summary["Jumlah"] / len(cluster_frame) * 100
                ).round(1)
                actual_clusters = len(cluster_profile_z)
                quality_columns = st.columns([1, 3], gap="medium")
                with quality_columns[0]:
                    st.metric(
                        "Skor Silhouette Rata-rata",
                        number(score, 2) if score is not None else "—",
                    )
                with quality_columns[1]:
                    st.caption(
                        "Skor dihitung pada variabel terstandarisasi; mendekati 1 berarti "
                        "anggota klaster lebih rapat dan antarklaster lebih terpisah. "
                        "Skor ini bersifat diagnostik, bukan ukuran dampak pembangunan."
                    )
                cluster_left, cluster_right = st.columns([1.35, 1], gap="large")
                with cluster_left:
                    section_title("Sebaran Wilayah Berdasarkan Indikator", f"{cluster_method} · {actual_clusters} kelompok")
                    cluster_plot = go.Figure()
                    for index, (cluster_name, cluster_group) in enumerate(cluster_frame.groupby("Klaster")):
                        cluster_plot.add_trace(go.Scatter(
                            x=cluster_group[cluster_features[0]], y=cluster_group[cluster_features[1]],
                            mode="markers", name=cluster_name, text=cluster_group["kab_kota"],
                            marker=dict(size=11, color=CLUSTER_COLORS[index % len(CLUSTER_COLORS)], line=dict(color="#fff", width=1)),
                            hovertemplate="%{text}<br>" + cluster_features_labels[0] + ": %{x:,.2f}<br>"
                            + cluster_features_labels[1] + ": %{y:,.2f}<extra></extra>",
                        ))
                    cluster_plot.update_layout(
                        xaxis_title=cluster_features_labels[0], yaxis_title=cluster_features_labels[1],
                        legend=dict(orientation="h", y=-.2),
                    )
                    chart(cluster_plot, 430)
                    st.caption(
                        "Tiap titik mewakili satu kabupaten/kota. Posisi memakai nilai indikator asli; "
                        "pengelompokan dihitung dari nilai yang telah distandarisasi. Arahkan kursor "
                        "ke titik untuk melihat nama wilayah."
                    )
                    st.markdown('<div class="ranking-values-heading">Anggota Tiap Klaster</div>', unsafe_allow_html=True)
                    members = cluster_frame[["Klaster", "kab_kota", *cluster_features]].copy()
                    members.columns = ["Klaster", "Kabupaten / Kota", *cluster_features_labels]
                    st.dataframe(members, width="stretch", hide_index=True, height=300)
                with cluster_right:
                    section_title("Karakteristik Relatif", "Skor baku dibandingkan dengan rata-rata provinsi")
                    heat_values = cluster_profile_z[cluster_features].to_numpy()
                    heat_text = [[f"{value:+.2f}" for value in row] for row in heat_values]
                    heat_limit = float(np.max(np.abs(heat_values))) or 1.0
                    profile_heatmap = go.Figure(go.Heatmap(
                        z=heat_values,
                        x=cluster_features_labels,
                        y=cluster_profile_z.index,
                        text=heat_text,
                        texttemplate="%{text}",
                        textfont=dict(size=11, color="#123F32"),
                        colorscale=[[0, "#64836B"], [.5, "#F5F2E8"], [1, "#C6A15B"]],
                        zmin=-heat_limit,
                        zmax=heat_limit,
                        zmid=0,
                        colorbar=dict(title="Z-score", thickness=10, tickfont=dict(size=9)),
                        hovertemplate="%{y}<br>%{x}: %{z:+.2f} SD<extra></extra>",
                    ))
                    profile_heatmap.update_layout(
                        xaxis_title=None, yaxis_title=None,
                        margin=dict(l=8, r=8, t=18, b=24),
                    )
                    chart(profile_heatmap, max(240, 66 * actual_clusters))
                    cluster_notes = []
                    for cluster_name, row in cluster_profile_z.iterrows():
                        high_feature = row.idxmax()
                        low_feature = row.idxmin()
                        high_score = row[high_feature]
                        low_score = row[low_feature]
                        if abs(high_score) < .25 and abs(low_score) < .25:
                            note = "profilnya dekat dengan rata-rata provinsi"
                        else:
                            descriptors = []
                            if high_score >= .25:
                                descriptors.append(
                                    f"di atas rata-rata pada "
                                    f"{cluster_features_labels[cluster_features.index(high_feature)]} "
                                    f"({high_score:+.2f} SD)"
                                )
                            if low_score <= -.25:
                                descriptors.append(
                                    f"di bawah rata-rata pada "
                                    f"{cluster_features_labels[cluster_features.index(low_feature)]} "
                                    f"({low_score:+.2f} SD)"
                                )
                            note = " dan ".join(descriptors) or "profilnya dekat dengan rata-rata provinsi"
                        cluster_notes.append(f"<div><b>{html.escape(cluster_name)}</b><span>{note}</span></div>")
                    st.markdown('<div class="cluster-insights">' + "".join(cluster_notes) + '</div>', unsafe_allow_html=True)
                    st.markdown('<div class="ranking-values-heading">Rata-rata Indikator dan Ukuran Klaster</div>', unsafe_allow_html=True)
                    st.dataframe(cluster_summary, width="stretch", hide_index=True, height=260)
                section_title("Peta Klaster Wilayah", f"{selected_year} · {actual_clusters} kelompok")
                render_cluster_map(
                    cluster_frame[["kab_kota", "Klaster"]],
                    key="cluster_region_map",
                    height=430,
                )
                cluster_legend = "".join(
                    f'<span style="display:inline-flex;align-items:center;gap:6px;margin-right:14px">'
                    f'<i style="width:11px;height:11px;border-radius:50%;background:{CLUSTER_COLORS[index % len(CLUSTER_COLORS)]}"></i>'
                    f'{html.escape(cluster_name)}</span>'
                    for index, cluster_name in enumerate(cluster_profile_z.index)
                )
                st.markdown(
                    f'<div class="map-note">{cluster_legend} · Hover wilayah untuk melihat anggota klaster.</div>',
                    unsafe_allow_html=True,
                )
                elbow_cluster_counts = list(range(2, min(6, distinct_rows) + 1))
                elbow_values = []
                for candidate_count in elbow_cluster_counts:
                    candidate_labels = kmeans_labels(
                        normalized,
                        candidate_count,
                        random_state=42,
                    )
                    candidate_wss = 0.0
                    for candidate_label in np.unique(candidate_labels):
                        candidate_group = normalized[candidate_labels == candidate_label]
                        candidate_center = candidate_group.mean(axis=0)
                        candidate_wss += float(
                            ((candidate_group - candidate_center) ** 2).sum()
                        )
                    elbow_values.append(candidate_wss)
                section_title(
                    "Evaluasi Jumlah Kelompok · Elbow",
                    "K-means pada indikator terstandarisasi",
                )
                elbow_figure = go.Figure(go.Scatter(
                    x=elbow_cluster_counts,
                    y=elbow_values,
                    mode="lines+markers",
                    line=dict(color="#1C5140", width=2.5),
                    marker=dict(size=8, color="#C6A15B"),
                    hovertemplate="k = %{x}<br>Within-cluster SS = %{y:.2f}<extra></extra>",
                ))
                elbow_figure.add_vline(
                    x=k,
                    line_dash="dash",
                    line_color="#C6A15B",
                    annotation_text=f"k terpilih = {k}",
                )
                elbow_figure.update_layout(
                    xaxis_title="Jumlah klaster (k)",
                    yaxis_title="Within-cluster sum of squares",
                )
                chart(elbow_figure, 280)
                st.caption(
                    "Penurunan WSS yang melambat dapat membantu menilai jumlah k, tetapi "
                    "tidak otomatis menentukan satu pilihan terbaik. Garis putus-putus "
                    "menandai jumlah k aktif; Silhouette dan pemahaman profil wilayah tetap perlu dipertimbangkan."
                )
                st.caption(
                    "Z-score positif berarti di atas rata-rata provinsi, negatif berarti di bawah; "
                    "besar nilainya menunjukkan jarak dalam simpangan baku. Klaster bersifat eksploratif."
                )

elif page == "Indikator Pembangunan":
    indicator_map = {
        "IPM": ("ipm", "poin", 2),
        "PDRB per Kapita": ("pdrb", "ribu rupiah", 0),
        "Kemiskinan": ("kemiskinan", "%", 2),
        "Penduduk": ("penduduk", "juta jiwa", 2),
    }
    indicator_column, indicator_unit, indicator_precision = indicator_map[selected_indicator]
    indicator_series = series[series["tahun"] <= selected_year].copy()
    section_title(
        f"Analisis {selected_indicator} · {scope_title}",
        f"Tren {all_years[0]}–{selected_year}",
    )
    available_locations = sorted(current_province["kab_kota"].unique())
    default_locations = (
        [selected_scope]
        if selected_scope != "Seluruh Jawa Barat"
        else current_province.nlargest(4, "penduduk")["kab_kota"].tolist()
    )
    chart_locations = st.multiselect(
        "Bandingkan Kabupaten dan Kota",
        available_locations,
        default=default_locations,
        key="indicator_comparison_locations",
    )
    if len(chart_locations) > len(CATEGORICAL_COLORS):
        st.caption(
            "Warna akan berulang untuk lebih dari enam wilayah. Pilih maksimal enam wilayah "
            "agar garis lebih mudah dibedakan."
        )
    selected_trend = data[
        data["kab_kota"].isin(chart_locations) & (data["tahun"] <= selected_year)
    ].copy()
    section_title(
        f"Tren {selected_indicator}",
        f"{all_years[0]}–{selected_year}",
    )
    if not chart_locations:
        st.info("Pilih setidaknya satu wilayah untuk membandingkan tren indikator.")
    else:
        comparison_figure = go.Figure()
        comparison_palette = CATEGORICAL_COLORS
        for index, (location, location_data) in enumerate(selected_trend.groupby("kab_kota")):
            comparison_values = location_data[indicator_column].astype(float)
            if indicator_column == "penduduk":
                comparison_values = comparison_values / 1_000_000
            comparison_figure.add_trace(go.Scatter(
                x=location_data["tahun"],
                y=comparison_values,
                mode="lines+markers",
                name=location,
                line=dict(color=comparison_palette[index % len(comparison_palette)], width=2.5),
                marker=dict(size=7),
                hovertemplate=(
                    f"{location}<br>Tahun %{{x}}<br>{selected_indicator}: "
                    f"%{{y:,.{indicator_precision}f}} {indicator_unit}<extra></extra>"
                ),
            ))
        comparison_figure.update_layout(
            xaxis=dict(dtick=1, title="Tahun"),
            yaxis_title=f"{selected_indicator} ({indicator_unit})",
            legend=dict(orientation="h", y=-.2),
        )
        chart(comparison_figure, 430)

        selected_year_rows = current_province[
            current_province["kab_kota"].isin(chart_locations)
        ].copy()
        selected_year_rows["nilai_tampil"] = selected_year_rows[indicator_column].astype(float)
        if indicator_column == "penduduk":
            selected_year_rows["nilai_tampil"] /= 1_000_000
        selected_year_rows = selected_year_rows.sort_values(
            ["nilai_tampil", "kab_kota"], ascending=[False, True], kind="mergesort"
        )
        st.markdown(
            f'<div class="chart-summary"><b>Ringkasan {selected_year}</b>'
            f'<span>{len(selected_year_rows)} wilayah ditampilkan</span>'
            f'<span>Tertinggi: {html.escape(str(selected_year_rows.iloc[0]["kab_kota"]))} '
            f'({number(selected_year_rows.iloc[0]["nilai_tampil"], indicator_precision)} {html.escape(indicator_unit)})</span>'
            f'<span>Terendah: {html.escape(str(selected_year_rows.iloc[-1]["kab_kota"]))} '
            f'({number(selected_year_rows.iloc[-1]["nilai_tampil"], indicator_precision)} {html.escape(indicator_unit)})</span></div>',
            unsafe_allow_html=True,
        )
    indicator_values = current_province[indicator_column].astype(float)
    indicator_current = float(current[indicator_column])
    if indicator_column == "penduduk":
        indicator_display = indicator_current / 1_000_000
        mean_display = float(indicator_values.mean()) / 1_000_000
        median_display = float(indicator_values.median()) / 1_000_000
        indicator_unit = "juta jiwa"
    else:
        indicator_display = indicator_current
        mean_display = float(indicator_values.mean())
        median_display = float(indicator_values.median())
    minimum_display = float(indicator_values.min())
    maximum_display = float(indicator_values.max())
    if indicator_column == "penduduk":
        minimum_display /= 1_000_000
        maximum_display /= 1_000_000
    stat_columns = st.columns(4, gap="medium")
    stats = [
        ("Nilai wilayah aktif", number(indicator_display, indicator_precision), scope_title),
        ("Rata-rata kabupaten/kota", number(mean_display, indicator_precision), f"{selected_year} · Jawa Barat"),
        ("Median kabupaten/kota", number(median_display, indicator_precision), f"{selected_year} · Jawa Barat"),
        (
            "Rentang antardaerah",
            f"{number(minimum_display, indicator_precision)}–{number(maximum_display, indicator_precision)}",
            f"Min–maks · {province_count} wilayah",
        ),
    ]
    for column, (label, value, note) in zip(stat_columns, stats):
        with column:
            st.markdown(
                f'<div class="indicator-stat"><span>{html.escape(label)}</span>'
                f'<strong>{html.escape(value)}</strong><small>{html.escape(note)} · {html.escape(indicator_unit)}</small></div>',
                unsafe_allow_html=True,
            )
    if selected_scope != "Seluruh Jawa Barat":
        is_poverty = indicator_column == "kemiskinan"
        position = location_rank(current_province, indicator_column, selected_scope, ascending=is_poverty)
        reference = "terendah" if is_poverty else "tertinggi"
        comparison_delta = indicator_display - mean_display
        st.markdown(
            f'<div class="indicator-context"><b>{html.escape(selected_scope)}</b> berada di peringkat '
            f'#{position} dari {province_count} untuk nilai {reference} pada {selected_year}. '
            f'Selisih terhadap rata-rata Jawa Barat: '
            f'{"+" if comparison_delta >= 0 else "−"}{number(abs(comparison_delta), indicator_precision)} '
            f'{html.escape(indicator_unit)}.</div>',
            unsafe_allow_html=True,
        )
    indicator_left, indicator_right = st.columns([1.35, 1], gap="large")
    with indicator_left:
        st.markdown('<div class="content-card">', unsafe_allow_html=True)
        trend_note = (
            "Total penduduk Jawa Barat" if indicator_column == "penduduk"
            else "Rata-rata 27 kabupaten/kota"
        ) if selected_scope == "Seluruh Jawa Barat" else "Nilai tahunan satu wilayah"
        section_title(f"Perkembangan {selected_indicator}", trend_note)
        trend_values = indicator_series[indicator_column].astype(float)
        if indicator_column == "penduduk":
            trend_values = trend_values / 1_000_000
        indicator_figure = go.Figure(go.Scatter(
            x=indicator_series["tahun"], y=trend_values, mode="lines+markers+text",
            line=dict(color=INDICATOR_LINE_COLORS[indicator_column], width=2.5),
            marker=dict(size=9, color=INDICATOR_LINE_COLORS[indicator_column], line=dict(color="#fff", width=1.5)),
            text=trend_values.map(lambda value: number(value, indicator_precision)),
            textposition="top center",
            hovertemplate=f"Tahun %{{x}}<br>{selected_indicator}: %{{y:,.{indicator_precision}f}} {indicator_unit}<extra></extra>",
        ))
        format_year_axis(indicator_figure, indicator_series["tahun"])
        indicator_figure.update_layout(yaxis_title=f"{selected_indicator} ({indicator_unit})")
        chart(indicator_figure, 360)
        st.markdown('</div>', unsafe_allow_html=True)
    with indicator_right:
        section_title(f"{selected_indicator} · {selected_year}", "Seluruh kabupaten dan kota")
        ranked = current_province.sort_values(indicator_column, ascending=True).copy()
        rank_values = ranked[indicator_column] / 1_000_000 if indicator_column == "penduduk" else ranked[indicator_column]
        rank_axis = "Juta jiwa" if indicator_column == "penduduk" else f"{selected_indicator} ({indicator_unit})"
        rank_maximum = float(rank_values.max())
        rank_figure = go.Figure(go.Bar(
            x=rank_values, y=ranked["kab_kota"], orientation="h",
            marker=dict(
                color=rank_bar_colors(
                    rank_values,
                    ranked["kab_kota"],
                    selected_scope if selected_scope != "Seluruh Jawa Barat" else None,
                ),
                line=dict(color="#FCFBF7", width=.6),
            ),
            text=rank_values.map(
                lambda value: number(value, indicator_precision)
            ),
            textposition="outside",
            textfont=dict(color="#26352D", size=9),
            cliponaxis=False,
            hovertemplate=(
                "%{y}<br>" + html.escape(selected_indicator) + ": "
                + f"%{{x:,.{indicator_precision}f}} {html.escape(indicator_unit)}<extra></extra>"
            ),
        ))
        rank_figure.update_layout(
            xaxis_title=rank_axis,
            yaxis_title=None,
            xaxis=dict(
                showgrid=True,
                gridcolor="#D9DED5",
                range=[0, rank_maximum * 1.18],
            ),
            yaxis=dict(categoryorder="total ascending", tickfont=dict(size=10)),
            bargap=.2,
        )
        chart(rank_figure, 520)
        st.caption(
            "Warna menandai nilai tertinggi (forest), terendah (sage), "
            "dan wilayah terpilih (emas)."
        )
    first_value = float(indicator_series.iloc[0][indicator_column])
    last_value = float(indicator_series.iloc[-1][indicator_column])
    if indicator_column == "penduduk":
        first_value /= 1_000_000
        last_value /= 1_000_000
    percent_change = (last_value - first_value) / first_value * 100 if first_value else None
    percent_text = (
        f"Perubahan relatif: {number(percent_change, 1)}%"
        if percent_change is not None
        else "Perubahan relatif tidak tersedia"
    )
    st.markdown(
        f'<div class="chart-summary"><b>Ringkasan perubahan</b>'
        f'<span>{all_years[0]}: {number(first_value, indicator_precision)} {html.escape(indicator_unit)}</span>'
        f'<span>{selected_year}: {number(last_value, indicator_precision)} {html.escape(indicator_unit)}</span>'
        f'<span>Perubahan: {number(last_value - first_value, indicator_precision)} {html.escape(indicator_unit)}</span>'
        f'<span>{percent_text}</span></div>',
        unsafe_allow_html=True,
    )

elif page == "Kesejahteraan":
    section_title(f"Kualitas Hidup · {scope_title}", f"Data tahunan · {all_years[0]}–{selected_year}")
    welfare_left, welfare_right = st.columns([1.15, 1], gap="medium")
    with welfare_left:
        st.markdown('<div class="content-card">', unsafe_allow_html=True)
        section_title("Tren IPM", "Skala 0–100")
        ipm_trend = go.Figure(go.Scatter(
            x=series_to_year["tahun"], y=series_to_year["ipm"], mode="lines+markers+text",
            line=dict(color="#1C5140", width=2.5), marker=dict(size=9, color="#FCFBF7", line=dict(color="#1C5140", width=2)),
            text=series_to_year["ipm"].map(lambda value: number(value, 2)), textposition="top center",
            hovertemplate="Tahun %{x}<br>IPM %{y:.2f}<extra></extra>",
        ))
        format_year_axis(ipm_trend, series_to_year["tahun"])
        chart(ipm_trend, 320)
        st.markdown('</div>', unsafe_allow_html=True)
    with welfare_right:
        st.markdown('<div class="content-card">', unsafe_allow_html=True)
        section_title("Perbandingan IPM", f"Tahun {selected_year}")
        ipm_ranked = current_province.sort_values("ipm", ascending=True).copy()
        focus_names = {selected_scope} if selected_scope != "Seluruh Jawa Barat" else set()
        ipm_rank_maximum = float(ipm_ranked["ipm"].max())
        compare_ipm = go.Figure(go.Bar(
            x=ipm_ranked["ipm"], y=ipm_ranked["kab_kota"], orientation="h",
            marker=dict(color=rank_bar_colors(
                ipm_ranked["ipm"], ipm_ranked["kab_kota"],
                next(iter(focus_names), None),
            )),
            text=ipm_ranked["ipm"].map(lambda value: number(value, 2)),
            textposition="outside", textfont=dict(color="#26352D", size=9),
            cliponaxis=False,
            hovertemplate="%{y}<br>IPM: %{x:.2f} poin<extra></extra>",
        ))
        compare_ipm.update_layout(
            yaxis=dict(categoryorder="total ascending", tickfont=dict(size=10)),
            xaxis=dict(range=[0, ipm_rank_maximum * 1.18], showgrid=True, gridcolor="#D9DED5"),
            xaxis_title="IPM (poin)",
        )
        chart(compare_ipm, 400)
        st.markdown('</div>', unsafe_allow_html=True)
    level = "tinggi" if current["ipm"] >= 70 else "sedang" if current["ipm"] >= 60 else "rendah"
    ipm_change_text = number(ipm_delta, 2) if ipm_delta is not None else "—"
    st.markdown(
        f'<div class="callout green-callout"><span class="callout-symbol">◇</span><div>'
        f'<b>IPM kategori {level}</b><p>Nilai {number(current["ipm"], 2)} pada {selected_year}. '
        f'Perubahan dari tahun sebelumnya: {ipm_change_text} poin.</p></div></div>',
        unsafe_allow_html=True,
    )

elif page == "Ekonomi":
    section_title(f"PDRB per Kapita · {scope_title}", f"Ribu rupiah · {all_years[0]}–{selected_year}")
    econ_left, econ_right = st.columns([1.35, 1], gap="medium")
    with econ_left:
        st.markdown('<div class="content-card">', unsafe_allow_html=True)
        section_title("Perubahan PDRB per Kapita", "Ribu rupiah")
        econ_fig = go.Figure()
        change_directions = set()
        for index in range(1, len(series_to_year)):
            previous_point = series_to_year.iloc[index - 1]
            current_point = series_to_year.iloc[index]
            direction = "Kenaikan nilai" if current_point["pdrb"] >= previous_point["pdrb"] else "Penurunan nilai"
            color = "#1C5140" if direction == "Kenaikan nilai" else "#C6A15B"
            econ_fig.add_trace(go.Scatter(
                x=[previous_point["tahun"], current_point["tahun"]],
                y=[previous_point["pdrb"], current_point["pdrb"]],
                mode="lines",
                name=direction,
                showlegend=direction not in change_directions,
                line=dict(color=color, width=2.8),
                hovertemplate="Tahun %{x}<br>PDRB per Kapita: Rp %{y:,.0f} ribu<extra></extra>",
            ))
            change_directions.add(direction)
        pdrb_direction_colors = [
            "#C6A15B",
            *[
                "#1C5140" if series_to_year.iloc[index]["pdrb"] >= series_to_year.iloc[index - 1]["pdrb"]
                else "#C6A15B"
                for index in range(1, len(series_to_year))
            ],
        ]
        econ_fig.add_trace(go.Scatter(
            x=series_to_year["tahun"],
            y=series_to_year["pdrb"],
            mode="markers+text",
            name="Nilai PDRB per Kapita",
            showlegend=False,
            marker=dict(size=8, color=pdrb_direction_colors, line=dict(color="#fff", width=1.5)),
            text=series_to_year["pdrb"].map(lambda value: f"Rp {number(value)} ribu"),
            textposition="top center",
            hovertemplate="Tahun %{x}<br>PDRB per Kapita: Rp %{y:,.0f} ribu<extra></extra>",
        ))
        format_year_axis(econ_fig, series_to_year["tahun"])
        econ_fig.update_layout(showlegend=True, legend=dict(orientation="h", y=-.25))
        chart(econ_fig, 320)
        st.caption(
            "Hijau menandai kenaikan dan emas menandai penurunan nilai antartahun; "
            "data ini bukan laju pertumbuhan ekonomi."
        )
        st.markdown('</div>', unsafe_allow_html=True)
    with econ_right:
        st.markdown('<div class="content-card">', unsafe_allow_html=True)
        section_title("PDRB per Kapita", f"Tahun {selected_year}")
        econ_ranked = current_province.sort_values("pdrb", ascending=True).copy()
        focus_names = {selected_scope} if selected_scope != "Seluruh Jawa Barat" else set()
        econ_rank_maximum = float(econ_ranked["pdrb"].max())
        econ_compare = go.Figure(go.Bar(
            x=econ_ranked["pdrb"], y=econ_ranked["kab_kota"], orientation="h",
            marker=dict(color=rank_bar_colors(
                econ_ranked["pdrb"], econ_ranked["kab_kota"],
                next(iter(focus_names), None),
            )),
            text=econ_ranked["pdrb"].map(lambda value: number(value, 0)),
            textposition="outside", textfont=dict(color="#26352D", size=9),
            cliponaxis=False,
            hovertemplate="%{y}<br>PDRB per Kapita: Rp %{x:,.0f} ribu<extra></extra>",
        ))
        econ_compare.update_layout(
            yaxis=dict(categoryorder="total ascending", tickfont=dict(size=10)),
            xaxis=dict(
                range=[0, econ_rank_maximum * 1.18],
                showgrid=True,
                gridcolor="#D9DED5",
            ),
            xaxis_title="PDRB per Kapita (ribu rupiah)",
        )
        chart(econ_compare, 510)
        st.markdown('</div>', unsafe_allow_html=True)
    median_pdrb = current_province["pdrb"].median()
    versus_median = current["pdrb"] - median_pdrb
    st.markdown(
        f'<div class="callout"><span class="callout-symbol">↗</span><div><b>Posisi terhadap median Jawa Barat</b>'
        f'<p>PDRB per kapita {number(abs(versus_median))} ribu rupiah '
        f'{"di atas" if versus_median >= 0 else "di bawah"} median kabupaten/kota {number(median_pdrb)} ribu.</p></div></div>',
        unsafe_allow_html=True,
    )

elif page == "Data Statistik":
    section_title(
        "Tabel Data Statistik",
        f"Dataset sumber · {len(data)} baris · {min(all_years)}–{max(all_years)}",
    )
    data_filter_columns = FilterBar("statistics").columns([1.3, 1, 1.5], gap="medium")
    with data_filter_columns[0]:
        data_scope = st.selectbox(
            "Wilayah tabel",
            scope_options,
            index=scope_options.index(selected_scope),
            key="data_table_scope",
        )
    with data_filter_columns[1]:
        data_year_range = st.slider(
            "Rentang tahun",
            min_value=int(min(all_years)),
            max_value=int(max(all_years)),
            value=(int(min(all_years)), int(max(all_years))),
            step=1,
            key="data_table_year_range",
        )
    data_indicator_labels = {
        "IPM": "ipm",
        "PDRB per Kapita (ribu rupiah)": "pdrb",
        "Kemiskinan (%)": "kemiskinan",
        "Penduduk (jiwa)": "penduduk",
    }
    with data_filter_columns[2]:
        selected_data_labels = st.multiselect(
            "Indikator tabel",
            list(data_indicator_labels),
            default=list(data_indicator_labels),
            key="data_table_indicators",
        )

    data_subset = data[
        data["tahun"].between(data_year_range[0], data_year_range[1])
    ].copy()
    if data_scope != "Seluruh Jawa Barat":
        data_subset = data_subset[data_subset["kab_kota"] == data_scope]
    if not selected_data_labels:
        st.info("Pilih setidaknya satu indikator untuk menampilkan tabel.")
    elif data_subset.empty:
        st.info("Tidak ada catatan pada kombinasi filter tersebut.")
    else:
        data_table = data_subset[["kab_kota", "tahun"]].copy()
        data_table = data_table.rename(columns={
            "kab_kota": "Kabupaten / Kota",
            "tahun": "Tahun",
        })
        for label in selected_data_labels:
            data_table[label] = data_subset[data_indicator_labels[label]].to_numpy()
        data_table = data_table.sort_values(
            ["Tahun", "Kabupaten / Kota"], kind="mergesort"
        )
        st.dataframe(
            data_table,
            hide_index=True,
            width="stretch",
            height=460,
            column_config={
                label: st.column_config.NumberColumn(format="localized")
                for label in selected_data_labels
            },
        )
        st.download_button(
            "Unduh hasil filter sebagai CSV",
            data_table.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"data_jawa_barat_{data_year_range[0]}_{data_year_range[1]}.csv",
            mime="text/csv",
            width="stretch",
        )

        trend_label = st.selectbox(
            "Indikator untuk grafik perkembangan",
            selected_data_labels,
            key="data_table_trend_indicator",
        )
        trend_column = data_indicator_labels[trend_label]
        if data_scope == "Seluruh Jawa Barat":
            trend_summary = data_subset.groupby("tahun", as_index=False).agg(
                nilai=(trend_column, "sum" if trend_column == "penduduk" else "mean")
            )
        else:
            trend_summary = data_subset[["tahun", trend_column]].rename(
                columns={trend_column: "nilai"}
            )
        trend_values = trend_summary["nilai"].astype(float)
        trend_unit = "jiwa"
        trend_precision = 2 if trend_column in {"ipm", "kemiskinan"} else 0
        if trend_column == "penduduk":
            trend_values = trend_values / 1_000_000
            trend_unit = "juta jiwa"
        elif trend_column == "ipm":
            trend_unit = "poin"
        elif trend_column == "pdrb":
            trend_unit = "ribu rupiah"
        else:
            trend_unit = "%"
        data_trend_figure = go.Figure(go.Scatter(
            x=trend_summary["tahun"],
            y=trend_values,
            mode="lines+markers+text",
            line=dict(
                color=INDICATOR_LINE_COLORS[trend_column],
                width=2.5,
            ),
            marker=dict(size=8, color="#C6A15B"),
            text=trend_values.map(
                lambda value: number(value, trend_precision)
            ),
            textposition="top center",
            textfont=dict(color="#26352D", size=10),
            hovertemplate=f"Tahun %{{x}}<br>{trend_label}: %{{y:,.{trend_precision}f}} {trend_unit}<extra></extra>",
        ))
        format_year_axis(data_trend_figure, trend_summary["tahun"])
        data_trend_figure.update_layout(yaxis_title=f"{trend_label} · {trend_unit}")
        chart(data_trend_figure, 330)
        st.caption(
            "Untuk seluruh Jawa Barat, IPM, PDRB per kapita, dan kemiskinan diringkas "
            "sebagai rata-rata kabupaten/kota; penduduk ditampilkan sebagai total."
        )

elif page == "Data BPS resmi":
    try:
        (
            bps_observations,
            bps_comparisons,
            _,
            bps_manifest,
        ) = load_bps_publication_bundle()
    except (OSError, ValueError, KeyError, json.JSONDecodeError, pd.errors.ParserError) as error:
        st.error(f"Ekstrak BPS tidak dapat dimuat: {html.escape(str(error))}")
        st.stop()

    st.info(
        "Detail hash provenance, nilai sumber yang perlu ditinjau, dan audit "
        "tumpang-tindih tersedia pada halaman Validasi Data."
    )

    table_options = (
        bps_observations[
            ["table_key", "table_no", "table_title", "source_id"]
        ]
        .drop_duplicates()
        .set_index("table_key")
    )
    table_keys = table_options.index.tolist()
    bps_filter_columns = FilterBar("bps").columns([1.7, 1.6, 1, 1.2], gap="medium")
    with bps_filter_columns[0]:
        selected_bps_table = st.selectbox(
            "Tabel publikasi",
            table_keys,
            format_func=lambda key: (
                f"{table_options.loc[key, 'table_no']} · "
                f"{table_options.loc[key, 'table_title']}"
            ),
            key="bps_publication_table",
        )

    selected_table_data = bps_observations[
        bps_observations["table_key"] == selected_bps_table
    ].copy()
    indicator_options = (
        selected_table_data[["indicator_id", "indicator_name", "unit"]]
        .drop_duplicates()
        .reset_index(drop=True)
    )
    indicator_labels = {
        row["indicator_id"]: f"{row['indicator_name']} · {row['unit']}"
        for _, row in indicator_options.iterrows()
    }
    with bps_filter_columns[1]:
        selected_bps_indicator = st.selectbox(
            "Indikator",
            indicator_options["indicator_id"].tolist(),
            format_func=lambda indicator_id: indicator_labels[indicator_id],
            key="bps_publication_indicator",
        )

    bps_series = selected_table_data[
        selected_table_data["indicator_id"] == selected_bps_indicator
    ].copy()
    available_periods = sorted(bps_series["observation_period"].dropna().unique())
    with bps_filter_columns[2]:
        selected_bps_period = st.selectbox(
            "Periode observasi",
            available_periods,
            key="bps_publication_period",
        )
    available_regions = sorted(bps_series["region_name"].dropna().unique())
    region_filter_options = ["Semua wilayah", *available_regions]
    with bps_filter_columns[3]:
        selected_bps_region = st.selectbox(
            "Wilayah",
            region_filter_options,
            key="bps_publication_region",
        )

    selected_period_data = bps_series[
        bps_series["observation_period"] == selected_bps_period
    ].copy()
    if selected_bps_region != "Semua wilayah":
        selected_period_data = selected_period_data[
            selected_period_data["region_name"] == selected_bps_region
        ]
    numeric_period_data = selected_period_data[
        (selected_period_data["value_status"] == "numeric")
        & selected_period_data["value"].notna()
    ].copy()
    flagged_period_data = selected_period_data[
        selected_period_data["value_status"] == "source_decimal_dot"
    ]

    selected_source_id = str(selected_table_data.iloc[0]["source_id"])
    publication = bps_manifest["publications"][selected_source_id]
    table_metadata = next(
        table for table in bps_manifest["validation"]["tables"]
        if table["table_key"] == selected_bps_table
    )
    pdf_pages = sorted(selected_table_data["source_pdf_page"].unique())
    st.markdown(
        f"[{html.escape(publication['title'])}]({publication['url']}) · "
        f"Tabel {html.escape(str(table_metadata['table_no']))} · "
        f"halaman PDF {', '.join(str(int(page)) for page in pdf_pages)} · "
        f"rilis {html.escape(publication['release_date'])} · "
        f"ekstraksi {html.escape(bps_manifest['created_at_utc'])}"
    )
    if table_metadata.get("note"):
        st.caption(html.escape(table_metadata["note"]))
    if not flagged_period_data.empty:
        st.warning(
            "Nilai bertanda peringatan pada periode ini tidak dipakai dalam visualisasi; "
            "teks nilai sumber tetap ditampilkan di tabel."
        )

    if selected_bps_region == "Semua wilayah":
        regional_data = numeric_period_data[
            numeric_period_data["region_type"].isin(["kabupaten", "kota"])
        ].copy()
        province_data = numeric_period_data[
            numeric_period_data["region_type"] == "provinsi"
        ]
        if not province_data.empty:
            province_value = float(province_data.iloc[0]["value"])
            st.metric(
                "Nilai agregat Provinsi Jawa Barat",
                f"{number(province_value, 2 if not province_value.is_integer() else 0)} "
                f"{province_data.iloc[0]['unit']}",
            )
        current_geo_names = set(geo_names)
        if (
            regional_data["region_name"].nunique() == 27
            and set(regional_data["region_name"]) == current_geo_names
        ):
            precision = (
                2 if (regional_data["value"] % 1).abs().gt(1e-9).any() else 0
            )
            map_frame = regional_data.rename(columns={
                "region_name": "kab_kota",
                "value": "bps",
            })
            map_column, ranking_column = st.columns([1.2, 1], gap="large")
            with map_column:
                section_title(
                    f"Peta {indicator_labels[selected_bps_indicator]}",
                    f"Periode {selected_bps_period}",
                )
                render_region_map(
                    map_frame,
                    "bps",
                    f"{indicator_labels[selected_bps_indicator]}",
                    key="bps_official_thematic_map",
                    height=430,
                    decimals=precision,
                )
            with ranking_column:
                section_title("Perbandingan Kabupaten/Kota", selected_bps_period)
                ranking = regional_data.sort_values(
                    ["value", "region_name"], kind="mergesort"
                )
                ranking_values = ranking["value"].astype(float)
                ranking_maximum = float(ranking_values.max())
                ranking_axis_maximum = (
                    ranking_maximum * 1.18 if ranking_maximum > 0 else 1
                )
                ranking_chart = go.Figure(go.Bar(
                    x=ranking_values,
                    y=ranking["region_name"],
                    orientation="h",
                    marker=dict(
                        color=rank_bar_colors(
                            ranking_values,
                            ranking["region_name"],
                        ),
                        line=dict(color="#FCFBF7", width=.6),
                    ),
                    text=ranking_values.map(
                        lambda value: number(value, precision)
                    ),
                    textposition="outside",
                    textfont=dict(color="#26352D", size=9),
                    cliponaxis=False,
                    hovertemplate=(
                        "%{y}<br>"
                        + html.escape(str(regional_data.iloc[0]["indicator_name"]))
                        + f": %{{x:,.{precision}f}} "
                        + html.escape(str(regional_data.iloc[0]["unit"]))
                        + "<extra></extra>"
                    ),
                ))
                ranking_chart.update_layout(
                    xaxis_title=indicator_labels[selected_bps_indicator],
                    yaxis_title=None,
                    xaxis=dict(
                        showgrid=True,
                        gridcolor="#D9DED5",
                        range=[0, ranking_axis_maximum],
                    ),
                    yaxis=dict(
                        categoryorder="total ascending",
                        tickfont=dict(size=10),
                    ),
                    bargap=.2,
                )
                chart(ranking_chart, 430)
                st.caption(
                    "Warna menandai nilai tertinggi (forest) dan terendah (sage)."
                )
        else:
            st.info(
                f"Peta dan peringkat tidak ditampilkan: {regional_data['region_name'].nunique()}/27 "
                "nilai wilayah berhasil diverifikasi untuk kombinasi indikator-periode ini."
            )
    else:
        if numeric_period_data.empty:
            st.info("Tidak ada nilai numerik terverifikasi untuk wilayah-periode pilihan.")
        else:
            selected_value = float(numeric_period_data.iloc[0]["value"])
            selected_unit = str(numeric_period_data.iloc[0]["unit"])
            st.metric(
                f"{selected_bps_region} · {selected_bps_period}",
                f"{number(selected_value, 2 if not selected_value.is_integer() else 0)} "
                f"{selected_unit}",
            )
        history = bps_series[
            (bps_series["region_name"] == selected_bps_region)
            & (bps_series["value_status"] == "numeric")
            & bps_series["value"].notna()
        ].sort_values(["year", "observation_period"], na_position="last")
        if len(history) > 1:
            history_chart = go.Figure(go.Scatter(
                x=history["observation_period"],
                y=history["value"],
                mode="lines+markers",
                line=dict(color="#1C5140", width=2.5),
                marker=dict(size=8, color="#C6A15B"),
                hovertemplate=(
                    "%{x}<br>"
                    + indicator_labels[selected_bps_indicator]
                    + ": %{y:,.2f}<extra></extra>"
                ),
            ))
            history_chart.update_layout(
                xaxis_title="Periode observasi",
                yaxis_title=indicator_labels[selected_bps_indicator],
            )
            chart(history_chart, 330)
        else:
            st.caption("Tabel ini belum menyediakan lebih dari satu periode untuk wilayah pilihan.")

    display_columns = [
        "region_name",
        "observation_period",
        "value",
        "unit",
        "value_status",
        "source_value",
        "source_pdf_page",
    ]
    display_data = selected_period_data[display_columns].rename(columns={
        "region_name": "Wilayah",
        "observation_period": "Periode observasi",
        "value": "Nilai numerik (kosong jika sumber tidak menyediakan)",
        "unit": "Satuan",
        "value_status": "Status nilai",
        "source_value": "Teks nilai pada ekstraksi PDF",
        "source_pdf_page": "Halaman PDF",
    })
    st.dataframe(display_data, hide_index=True, width="stretch", height=420)
    st.download_button(
        "Unduh hasil filter BPS sebagai CSV",
        display_data.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"bps_{selected_bps_table}_{selected_bps_period}.csv",
        mime="text/csv",
        width="stretch",
    )

    matching_manual = bps_comparisons[
        (bps_comparisons["table_no"].astype(str) == str(table_metadata["table_no"]))
        & (bps_comparisons["indicator_id"] == selected_bps_indicator)
    ].copy()
    with st.expander("Perbandingan dengan arsip data manual"):
        if matching_manual.empty:
            st.caption("Tidak ada pasangan wilayah-tahun-satuan yang sebanding untuk pilihan ini.")
        else:
            comparison_counts = matching_manual["comparison_status"].value_counts()
            st.caption(
                f"{len(matching_manual)} pasangan · "
                f"{comparison_counts.get('same', 0)} sama · "
                f"{comparison_counts.get('different', 0)} berbeda. "
                "Perbandingan tidak mengubah atau menggabungkan nilai sumber."
            )
            st.dataframe(matching_manual, hide_index=True, width="stretch")

elif page == "Validasi Data":
    section_title(
        "Validasi Data",
        "Audit ekstrak BPS 2026 dan dataset analisis manual",
    )
    section_title("Validasi Ekstrak BPS 2026", "Provenance, nilai tinjauan, dan konsistensi antar-tabel")
    try:
        (
            _,
            _,
            validation_bps_overlap_audit,
            validation_bps_manifest,
        ) = load_bps_publication_bundle()
    except (OSError, ValueError, KeyError, json.JSONDecodeError, pd.errors.ParserError) as error:
        st.error(f"Validasi ekstrak BPS tidak dapat dimuat: {html.escape(str(error))}")
    else:
        bps_validation = validation_bps_manifest["validation"]
        bps_status_label = (
            "Lolos dengan peringatan"
            if bps_validation["status"] == "passed_with_warnings"
            else "Lolos"
        )
        bps_source_warnings = bps_validation.get("warnings", [])
        bps_overlap_summary = bps_validation.get("cross_table_overlaps", {})
        bps_manual_summary = bps_validation.get("manual_comparison", {})
        st.success(
            f"{bps_status_label} · tiga berkas ekstrak cocok dengan hash provenance · "
            f"{len(bps_source_warnings)} nilai mentah ditahan dari visualisasi."
        )
        st.markdown(
            '<div class="audit-count-list">'
            '<div><b>Perbandingan dengan arsip manual</b><span>'
            f'{bps_manual_summary.get("matched_pairs", 0)} pasangan · '
            f'{bps_manual_summary.get("same", 0)} sama · '
            f'{bps_manual_summary.get("different", 0)} berbeda</span></div>'
            '<div><b>Tumpang-tindih antar-tabel BPS</b><span>'
            f'{bps_overlap_summary.get("pairs", 0)} pasangan · '
            f'{bps_overlap_summary.get("same", 0)} sama · '
            f'{bps_overlap_summary.get("different", 0)} berbeda · '
            f'{bps_overlap_summary.get("needs_review", 0)} perlu tinjauan</span></div>'
            '</div>',
            unsafe_allow_html=True,
        )

        hash_rows = [
            {
                "Berkas": validation_bps_manifest[file_key],
                "SHA-256 provenance": validation_bps_manifest[hash_key],
                "Status": "Cocok",
            }
            for file_key, hash_key in (
                ("observations_file", "observations_sha256"),
                ("manual_comparison_file", "manual_comparison_sha256"),
                ("cross_table_overlap_audit_file", "cross_table_overlap_audit_sha256"),
            )
        ]
        with st.expander("Hash berkas yang diverifikasi", expanded=False):
            st.dataframe(pd.DataFrame(hash_rows), hide_index=True, width="stretch")

        if bps_source_warnings:
            section_title(
                "Nilai Sumber yang Ditahan dari Visualisasi",
                "Teks sumber dipertahankan; nilai numeriknya tidak dipakai sebelum ditinjau",
            )
            warning_rows = []
            for warning in bps_source_warnings:
                warning_rows.append(
                    '<article class="validation-warning-row">'
                    '<div class="validation-warning-heading">'
                    f'<b>Tabel {html.escape(str(warning["table_no"]))} · '
                    f'{html.escape(str(warning["indicator_id"]))}</b>'
                    f'<span>{html.escape(str(warning["region_name"]))} · '
                    f'{html.escape(str(warning["observation_period"]))} · '
                    f'PDF hlm. {html.escape(str(warning["source_pdf_page"]))}</span>'
                    '</div>'
                    f'<code>{html.escape(str(warning["source_value"]))}</code>'
                    f'<p>{html.escape(str(warning["note"]))}</p>'
                    '</article>'
                )
            st.markdown(
                '<div class="validation-warning-list">'
                + "".join(warning_rows)
                + '</div>',
                unsafe_allow_html=True,
            )

        bps_overlap_conflicts = validation_bps_overlap_audit[
            validation_bps_overlap_audit["comparison_status"].isin(
                ["different", "needs_review"]
            )
        ]
        with st.expander("Rincian pasangan antar-tabel yang berbeda/perlu tinjauan", expanded=False):
            if bps_overlap_conflicts.empty:
                st.caption("Tidak ada pasangan berbeda atau perlu tinjauan.")
            else:
                conflict_columns = [
                    "indicator_name",
                    "region_name",
                    "observation_period",
                    "left_table_no",
                    "left_source_id",
                    "left_value",
                    "right_table_no",
                    "right_source_id",
                    "right_value",
                    "comparison_status",
                ]
                st.dataframe(
                    bps_overlap_conflicts[conflict_columns].rename(columns={
                        "indicator_name": "Indikator",
                        "region_name": "Wilayah",
                        "observation_period": "Periode",
                        "left_table_no": "Tabel A",
                        "left_source_id": "Publikasi A",
                        "left_value": "Nilai A",
                        "right_table_no": "Tabel B",
                        "right_source_id": "Publikasi B",
                        "right_value": "Nilai B",
                        "comparison_status": "Status",
                    }),
                    width="stretch",
                    hide_index=True,
                )
            st.download_button(
                "Unduh audit tumpang-tindih antar-tabel",
                data=validation_bps_overlap_audit.to_csv(index=False).encode("utf-8-sig"),
                file_name="bps_cross_table_overlap_audit.csv",
                mime="text/csv",
                key="bps_overlap_audit_download",
            )

    section_title(
        "Validasi Dataset Analisis",
        f"Data mentah dan olahan · {data_quality['rows']} observasi",
    )
    missing_total = sum(data_quality["missing_by_column"].values())
    invalid_numeric_total = sum(data_quality["invalid_numeric_by_column"].values())
    invalid_range_total = sum(data_quality["invalid_ranges"].values())
    outlier_total = sum(data_quality["outlier_counts"].values())
    quality_metrics = st.columns(4, gap="medium")
    quality_cards = [
        ("Baris sumber", str(data_quality["rows"]), "dipertahankan setelah transformasi"),
        ("Nilai kosong", str(missing_total), "tidak dihapus diam-diam"),
        ("Duplikat wilayah-tahun", str(data_quality["duplicate_region_year"]), "kunci observasi"),
        ("Nilai ekstrem IQR", str(outlier_total), "ditandai, tidak dihapus"),
    ]
    for column, (label, value, caption) in zip(quality_metrics, quality_cards):
        with column:
            st.markdown(
                f'<div class="indicator-stat"><span>{html.escape(label)}</span>'
                f'<strong>{html.escape(value)}</strong><small>{html.escape(caption)}</small></div>',
                unsafe_allow_html=True,
            )

    completeness_columns = st.columns([1, 1, 2], gap="medium")
    completeness_columns[0].markdown(
        f'<div class="indicator-stat"><span>Kelengkapan panel</span>'
        f'<strong>{data_quality["completeness"]["observed_observations"]}/'
        f'{data_quality["completeness"]["expected_observations"]}</strong>'
        f'<small>kombinasi kabupaten/kota dan tahun</small></div>',
        unsafe_allow_html=True,
    )
    completeness_columns[1].markdown(
        f'<div class="indicator-stat"><span>Kombinasi hilang</span>'
        f'<strong>{data_quality["completeness"]["missing_combination_count"]}</strong>'
        f'<small>ditolak sebagai pemeriksaan wajib</small></div>',
        unsafe_allow_html=True,
    )
    with completeness_columns[2]:
        st.markdown(
            '<div class="indicator-stat"><span>Status satuan</span>'
            '<strong>' + ("Lolos" if unit_consistency["is_valid"] else "Gagal") +
            '</strong><small>tipe numerik, rentang, dan metadata satuan</small></div>',
            unsafe_allow_html=True,
        )

    st.markdown(
        '<div class="callout green-callout"><span class="callout-symbol">✓</span><div>'
        f'<b>{"Dataset lolos pemeriksaan wajib." if data_quality["is_valid"] else "Ada pemeriksaan wajib yang gagal."}</b>'
        '<p>ETL membaca data mentah, merapikan spasi nama wilayah, mengonversi kolom numerik, '
        'memeriksa kelengkapan 27 wilayah × tahun, lalu menyimpan data olahan dan mencocokkan '
        'nama wilayah dengan GeoJSON. '
        'Data kosong, duplikat, nilai di luar batas domain, atau mismatch peta menghentikan analisis.</p>'
        '</div></div>',
        unsafe_allow_html=True,
    )
    quality_rows = []
    for column in ("ipm", "pdrb", "kemiskinan", "penduduk"):
        quality_rows.append({
            "Indikator": column.upper() if column == "ipm" else column.title(),
            "Kosong": data_quality["missing_by_column"][column],
            "Gagal konversi": data_quality["invalid_numeric_by_column"][column],
            "Di luar rentang domain": data_quality["invalid_ranges"][column],
            "Flag outlier IQR": str(data_quality["outlier_counts"][column]),
            "Tipe hasil ETL": str(data[column].dtype),
        })
    quality_rows.append({
        "Indikator": "Tahun",
        "Kosong": data_quality["missing_by_column"]["tahun"],
        "Gagal konversi": data_quality["invalid_numeric_by_column"]["tahun"],
        "Di luar rentang domain": data_quality["invalid_ranges"]["tahun"],
        "Flag outlier IQR": "—",
        "Tipe hasil ETL": str(data["tahun"].dtype),
    })
    st.dataframe(pd.DataFrame(quality_rows), hide_index=True, width="stretch")
    check_rows = [
        ("Nama kabupaten/kota dibersihkan spasinya", data_quality["normalized_names"]),
        ("Nama wilayah kosong", data_quality["blank_region_names"]),
        ("Duplikat seluruh baris", data_quality["duplicate_rows"]),
        ("Duplikat kunci wilayah-tahun", data_quality["duplicate_region_year"]),
        ("Konversi numerik gagal", invalid_numeric_total),
        ("Nilai di luar rentang domain", invalid_range_total),
        ("Kombinasi wilayah-tahun hilang", data_quality["completeness"]["missing_combination_count"]),
        ("Nama data tidak ada pada peta", len(data_quality["missing_from_map"])),
        ("Nama peta tidak ada pada data", len(data_quality["extra_in_map"])),
    ]
    st.dataframe(
        pd.DataFrame(check_rows, columns=["Pemeriksaan", "Jumlah"]),
        hide_index=True,
        width="stretch",
    )
    if data_quality["outlier_records"]:
        section_title("Nilai yang Ditandai sebagai Outlier", "Aturan 1,5 × IQR per tahun")
        st.warning(
            "20 flag IQR belum ditinjau terhadap tabel sumber resmi. Nilai tetap dipertahankan "
            "dan diberi status needs_manual_source_review."
        )
        st.dataframe(
            pd.DataFrame(data_quality["outlier_records"]),
            hide_index=True,
            width="stretch",
        )
    else:
        st.info("Tidak ada nilai yang melewati batas 1,5 × IQR pada indikator yang diperiksa.")
    st.caption(
        "Flag IQR hanya meminta pemeriksaan substantif; nilai tidak diubah atau dibuang. "
        "Atribusi BPS pada metadata belum terverifikasi. Judul publikasi, URL tabel, "
        "tahun rilis, dan tanggal ekstraksi belum tersedia."
    )

elif page == "Laporan & Ekspor":
    section_title(f"Laporan · {scope_title}", f"Tahun data {selected_year} · {len(current_scope_data)} baris")
    table = current_scope_data[["kab_kota", "tahun", "ipm", "pdrb", "kemiskinan", "penduduk"]].copy()
    table.columns = ["Kabupaten / Kota", "Tahun", "IPM", "PDRB per Kapita (ribu rupiah)", "Kemiskinan (%)", "Penduduk"]
    report_options = {
        "IPM": ("ipm", "poin", 2),
        "PDRB per Kapita": ("pdrb", "ribu rupiah", 0),
        "Kemiskinan": ("kemiskinan", "%", 2),
        "Penduduk": ("penduduk", "juta jiwa", 2),
    }
    report_indicator = st.selectbox("Indikator untuk Grafik Laporan", list(report_options), key="report_indicator")
    report_column, report_unit, report_precision = report_options[report_indicator]
    report_values = series_to_year[report_column].astype(float)
    if report_column == "penduduk":
        report_values = report_values / 1_000_000
    report_color = INDICATOR_LINE_COLORS[report_column]
    report_figure = go.Figure(go.Scatter(
        x=series_to_year["tahun"], y=report_values, mode="lines+markers+text",
        line=dict(color=report_color, width=2.5),
        marker=dict(size=9, color=report_color, line=dict(color="#fff", width=1.5)),
        text=report_values.map(lambda value: number(value, report_precision)),
        textposition="top center",
        hovertemplate=f"Tahun %{{x}}<br>{report_indicator}: %{{y:,.{report_precision}f}} {report_unit}<extra></extra>",
    ))
    format_year_axis(report_figure, series_to_year["tahun"])
    report_figure.update_layout(yaxis_title=f"{report_indicator} ({report_unit})")
    st.markdown('<div class="report-chart-heading">Pratinjau Grafik dalam Laporan</div>', unsafe_allow_html=True)
    chart(report_figure, 340)

    plot_html = pio.to_html(
        report_figure, full_html=False, include_plotlyjs="cdn",
        config={"responsive": True, "displayModeBar": False},
    )
    table_html = table.to_html(index=False, border=0, classes="report-data")
    report_html = (
        '<!doctype html><html lang="id"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>Laporan Jawa Barat · {html.escape(scope_title)} · {selected_year}</title></head>'
        '<body style="margin:0;padding:24px;background:#F5F2E8;color:#26352D;font:15px Segoe UI,Arial,sans-serif;line-height:1.55">'
        '<main style="max-width:1100px;margin:auto">'
        '<header style="padding:20px;border-left:3px solid #C6A15B;border-radius:3px;background:#FCFBF7">'
        '<small style="color:#123F32;font-weight:bold;letter-spacing:.5px">Pusat Data · Provinsi Jawa Barat</small>'
        f'<h1 style="margin:6px 0">Laporan {html.escape(scope_title)}</h1>'
        f'<p style="margin:0;color:#5c6961">Tahun {selected_year} · Sumber aktif: data manual lokal · '
        f'Atribusi BPS belum terverifikasi · Modifikasi file lokal: {get_dataset_file_update()} '
        f'· Ekstraksi: belum tercatat</p></header>'
        '<section style="margin-top:16px;padding:20px;border:1px solid #DEDCCF;border-radius:3px;background:#FCFBF7">'
        f'<h2>Tren {html.escape(report_indicator)}</h2>{plot_html}</section>'
        '<section style="margin-top:16px;padding:20px;border:1px solid #DEDCCF;border-radius:3px;background:#FCFBF7">'
        f'<h2>Data Wilayah · {selected_year}</h2>{table_html}</section>'
        f'<footer style="margin-top:18px;color:#5c6961;font-size:12px">Periode data {all_years[0]}–{all_years[-1]}. '
        'Tahun publikasi BPS tidak dicantumkan dalam CSV sumber.</footer></main></body></html>'
    )
    export_columns = st.columns([1, 1, 3], gap="small")
    with export_columns[0]:
        st.download_button(
            "Unduh CSV",
            table.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"data_jawa_barat_{selected_year}.csv",
            mime="text/csv",
            width="stretch",
        )
    with export_columns[1]:
        st.download_button(
            "Unduh Laporan HTML",
            report_html.encode("utf-8"),
            file_name=f"laporan_jawa_barat_{selected_year}.html",
            mime="text/html",
            width="stretch",
        )
    st.markdown('<div class="report-chart-heading">Data Dasar Laporan</div>', unsafe_allow_html=True)
    st.dataframe(
        table,
        width="stretch",
        hide_index=True,
        column_config={
            "Tahun": st.column_config.NumberColumn(format="%d"),
            "IPM": st.column_config.NumberColumn(format="localized"),
            "PDRB per Kapita (ribu rupiah)": st.column_config.NumberColumn(format="localized"),
            "Kemiskinan (%)": st.column_config.NumberColumn(format="localized"),
            "Penduduk": st.column_config.NumberColumn(format="localized"),
        },
    )
    st.markdown(
        f'<div class="data-note">Sumber aktif: data manual lokal · Atribusi BPS belum terverifikasi · '
        f'Periode data {all_years[0]}–{all_years[-1]} · Modifikasi file lokal: {get_dataset_file_update()} '
        f'· Ekstraksi: belum tercatat.</div>',
        unsafe_allow_html=True,
    )

else:
    section_title("Informasi Portal", "Metadata dan definisi indikator")
    try:
        info_bps_observations, info_bps_comparisons, _, info_bps_manifest = (
            load_bps_publication_bundle()
        )
        prepare_bps_dashboard_series(
            info_bps_observations,
            info_bps_comparisons,
            info_bps_manifest,
            locations,
        )
        dashboard_bps_status = (
            "Lolos; hash, provenance, cakupan, satuan, dan pembanding inti cocok "
            f"({info_bps_manifest['validation']['status']})"
        )
        dashboard_publication = info_bps_manifest["publications"]["dda_2026"]
    except (OSError, KeyError, ValueError) as error:
        dashboard_bps_status = f"Tidak dapat diverifikasi: {error}"
        dashboard_publication = {
            "title": "Provinsi Jawa Barat Dalam Angka 2026",
            "url": "https://jabar.bps.go.id/id/publication/2026/02/27/2f027354da10870634aa1648/provinsi-jawa-barat-dalam-angka-2026.html",
        }
        st.error(f"Validasi sumber Dashboard BPS gagal: {error}")
    info_left, info_right = st.columns([1.2, 1], gap="large")
    with info_left:
        st.markdown('<div class="content-card">', unsafe_allow_html=True)
        section_title("Sumber Dashboard dan Arsip", "Filter wilayah/tahun di atas mengacu pada arsip manual")
        metadata_rows = [
            ("Sumber Dashboard utama", dashboard_publication["title"]),
            ("Status Dashboard", dashboard_bps_status),
            (
                "Periode indikator inti",
                "PDRB per kapita 2021–2025; IPM 2022–2025; kemiskinan 2024–2025; penduduk 2025",
            ),
            (
                "URL publikasi Dashboard",
                dashboard_publication["url"],
            ),
            ("Sumber halaman analisis lama", "Dataset manual lokal; atribusi publikasi belum terverifikasi"),
            ("Data mentah manual", provenance["raw_file"]),
            ("Data olahan manual", provenance["processed_file"]),
            ("Periode arsip manual", f"{all_years[0]}–{all_years[-1]}"),
            ("Tanggal modifikasi arsip manual", get_dataset_file_update()),
            ("Wilayah terpilih pada arsip", scope_title),
            ("Tahun arsip yang dipilih", str(selected_year)),
            ("Jumlah observasi arsip manual", f"{len(data):,}"),
            ("Jumlah wilayah arsip manual", str(data["kab_kota"].nunique())),
        ]
        st.markdown(
            '<div class="metadata-list">' + "".join(
                f'<div><span>{html.escape(label)}</span><b>{html.escape(value)}</b></div>'
                for label, value in metadata_rows
            ) + '</div>',
            unsafe_allow_html=True,
        )
        st.markdown('</div>', unsafe_allow_html=True)
    with info_right:
        section_title("Tentang Indikator", "Satuan mengikuti file sumber")
        st.markdown(
            '<div class="guide-card">'
            '<div><span>IPM</span><p><b>Indeks Pembangunan Manusia</b><small>Indeks komposit untuk menggambarkan capaian pembangunan manusia.</small></p></div>'
            '<div><span>Rp</span><p><b>PDRB per Kapita</b><small>Nilai PDRB per kapita; angka pada dataset bersatuan ribu rupiah.</small></p></div>'
            '<div><span>%</span><p><b>Kemiskinan</b><small>Persentase penduduk miskin sesuai angka yang tercatat pada dataset.</small></p></div>'
            '<div><span>J</span><p><b>Penduduk</b><small>Jumlah penduduk pada setiap kabupaten/kota.</small></p></div>'
            '</div>',
            unsafe_allow_html=True,
        )
        provenance_rows = [
            {
                "Indikator": details["title"],
                "Satuan": details["unit"],
                "Status": "Belum terverifikasi detail publikasi",
                "URL": details["source_url"],
                "Rilis": details["release_year"] or "Belum terverifikasi",
                "Ekstraksi": details["extraction_date"] or "Belum tercatat",
            }
            for details in provenance["indicators"].values()
        ]
        section_title(
            "Provenance Dataset Manual (Legacy)",
            "Atribusi publikasi manual belum terverifikasi; nilai tidak dipakai Dashboard utama",
        )
        st.dataframe(pd.DataFrame(provenance_rows), hide_index=True, width="stretch")
    st.info("Menu Laporan & Ekspor menggunakan dataset manual 2021–2025 untuk halaman analisis lama.")
