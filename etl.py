"""Pipeline ETL reproducible untuk data Jawa Barat.

Tahapan: baca data mentah -> normalisasi kolom nama dan numerik -> validasi
lengkap wilayah-tahun, satuan, rentang, missing, duplikasi, dan peta ->
simpan data olahan -> catat validasi dan riwayat perubahan.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from analysis_utils import (
    check_panel_completeness,
    check_unit_consistency,
    compare_region_names,
    prepare_data,
)


ROOT = Path(__file__).resolve().parent
RAW_PATH = ROOT / "data" / "raw" / "jabar_2021_2025.csv"
LEGACY_RAW_PATH = ROOT / "data" / "jabar_2021_2025.csv"
PROCESSED_PATH = ROOT / "data" / "processed" / "jabar_2021_2025.csv"
METADATA_PATH = ROOT / "data" / "provenance.json"
VALIDATION_PATH = ROOT / "data" / "validation" / "jabar_2021_2025_validation.json"
CHANGE_LOG_PATH = ROOT / "data" / "logs" / "etl_changes.jsonl"
GEOJSON_PATH = ROOT / "Provinsi Jawa Barat-KAB_KOTA.geojson"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_etl() -> dict[str, object]:
    if not RAW_PATH.exists():
        raise FileNotFoundError(f"Data mentah tidak ditemukan: {RAW_PATH}")
    if not METADATA_PATH.exists():
        raise FileNotFoundError(f"Metadata provenance tidak ditemukan: {METADATA_PATH}")

    raw_frame = pd.read_csv(RAW_PATH)
    processed, quality = prepare_data(raw_frame)

    with GEOJSON_PATH.open("r", encoding="utf-8") as source:
        geojson = json.load(source)
    geography_names = [
        feature["properties"]["kab_kota"]
        for feature in geojson["features"]
    ]
    quality = compare_region_names(
        quality,
        processed["kab_kota"].unique(),
        geography_names,
    )

    with METADATA_PATH.open(encoding="utf-8") as source:
        metadata = json.load(source)
    completeness = check_panel_completeness(processed, geography_names)
    units = check_unit_consistency(processed, metadata)

    if completeness["missing_combination_count"]:
        quality["blocking_issues"] = [
            *quality["blocking_issues"],
            "missing_region_year_combinations",
        ]
    if not units["is_valid"]:
        quality["blocking_issues"] = [
            *quality["blocking_issues"],
            *units["blocking_issues"],
        ]
    quality["is_valid"] = not quality["blocking_issues"]
    quality["completeness"] = completeness
    quality["unit_consistency"] = units

    processed_before = processed.copy()
    PROCESSED_PATH.parent.mkdir(parents=True, exist_ok=True)
    processed.to_csv(PROCESSED_PATH, index=False)

    raw_hash = file_sha256(RAW_PATH)
    processed_hash = file_sha256(PROCESSED_PATH)
    generated_at = datetime.now(timezone.utc).isoformat()
    validation = {
        "generated_at": generated_at,
        "raw_file": str(RAW_PATH.relative_to(ROOT)).replace("\\", "/"),
        "processed_file": str(PROCESSED_PATH.relative_to(ROOT)).replace("\\", "/"),
        "raw_sha256": raw_hash,
        "processed_sha256": processed_hash,
        "raw_rows": len(raw_frame),
        "processed_rows": len(processed),
        "row_count_preserved": len(raw_frame) == len(processed),
        "values_unchanged": bool(
            raw_frame.loc[:, ["kab_kota", "tahun", "ipm", "pdrb", "kemiskinan", "penduduk"]]
            .rename(columns={"kab_kota": "kab_kota"})
            .assign(kab_kota=lambda frame: frame["kab_kota"].astype("string").str.strip())
            .sort_values(["tahun", "kab_kota"], kind="mergesort")
            .reset_index(drop=True)
            .astype(object)
            .equals(processed_before.astype(object))
        ),
        "quality": quality,
        "provenance_status": metadata["source_status"],
        "outlier_review_status": "unreviewed_manual_source_verification_required",
        "changes": [
            "Membaca data mentah tanpa mengubah nilai statistik.",
            "Merapikan spasi pada nama kabupaten/kota.",
            "Mengonversi kolom numerik ke tipe numerik yang sesuai.",
            "Mengurutkan baris berdasarkan tahun lalu nama wilayah.",
            "Menandai missing, duplikat, rentang, IQR outlier, dan mismatch peta.",
        ],
    }

    VALIDATION_PATH.parent.mkdir(parents=True, exist_ok=True)
    with VALIDATION_PATH.open("w", encoding="utf-8") as destination:
        json.dump(validation, destination, ensure_ascii=False, indent=2)

    CHANGE_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    change_record = {
        "generated_at": generated_at,
        "stage": "ETL rerun",
        "raw_sha256": raw_hash,
        "processed_sha256": processed_hash,
        "is_valid": quality["is_valid"],
        "row_count": len(processed),
        "missing_combinations": completeness["missing_combination_count"],
        "outlier_count": sum(quality["outlier_counts"].values()),
    }
    with CHANGE_LOG_PATH.open("a", encoding="utf-8") as destination:
        destination.write(json.dumps(change_record, ensure_ascii=False) + "\n")

    if LEGACY_RAW_PATH.exists():
        legacy_hash = file_sha256(LEGACY_RAW_PATH)
        if legacy_hash != raw_hash:
            raise ValueError(
                "Data mentah bawaan dan data legacy berbeda. "
                "Perbarui raw staging setelah meninjau sumber."
            )

    return validation


if __name__ == "__main__":
    result = run_etl()
    print(
        json.dumps(
            {
                "is_valid": result["quality"]["is_valid"],
                "processed_rows": result["processed_rows"],
                "missing_combinations": result["quality"]["completeness"]["missing_combination_count"],
            },
            ensure_ascii=False,
        )
    )
