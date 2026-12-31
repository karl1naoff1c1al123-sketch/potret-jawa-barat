from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd
from scipy import stats


REQUIRED_COLUMNS = (
    "kab_kota",
    "tahun",
    "ipm",
    "pdrb",
    "kemiskinan",
    "penduduk",
)
NUMERIC_COLUMNS = ("tahun", "ipm", "pdrb", "kemiskinan", "penduduk")
VALUE_COLUMNS = ("ipm", "pdrb", "kemiskinan", "penduduk")


def check_panel_completeness(
    frame: pd.DataFrame,
    geography_names: Sequence[str],
) -> dict[str, object]:
    observed = set(zip(frame["kab_kota"].dropna(), frame["tahun"].dropna()))
    years = sorted(frame["tahun"].dropna().unique().tolist())
    expected = {(str(region), int(year)) for region in geography_names for year in years}
    missing = sorted(
        [{"kab_kota": region, "tahun": year} for region, year in expected - observed],
        key=lambda row: (row["tahun"], row["kab_kota"]),
    )
    return {
        "expected_observations": len(expected),
        "observed_observations": len(observed),
        "missing_combinations": missing,
        "missing_combination_count": len(missing),
    }


def check_unit_consistency(
    frame: pd.DataFrame,
    metadata: dict[str, object],
) -> dict[str, object]:
    indicators = metadata.get("indicators", {})
    checks: dict[str, dict[str, object]] = {}
    blocking: list[str] = []

    for column in VALUE_COLUMNS:
        indicator = indicators.get(column, {})
        unit = str(indicator.get("unit", ""))
        type_valid = bool(pd.api.types.is_numeric_dtype(frame[column]))
        range_valid = True
        if column == "ipm":
            range_valid = bool(frame[column].dropna().between(0, 100).all())
        elif column == "kemiskinan":
            range_valid = bool(frame[column].dropna().between(0, 100).all())
        elif column in {"pdrb", "penduduk"}:
            range_valid = bool((frame[column].dropna() > 0).all())

        checks[column] = {
            "unit": unit,
            "type_numeric": type_valid,
            "range_consistent": range_valid,
            "expected_metadata_present": bool(unit),
        }
        if not type_valid or not range_valid or not unit:
            blocking.append(f"unit_consistency_{column}")

    return {
        "checks": checks,
        "blocking_issues": blocking,
        "is_valid": not blocking,
    }


def prepare_data(raw_frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, object]]:
    missing_columns = sorted(set(REQUIRED_COLUMNS) - set(raw_frame.columns))
    if missing_columns:
        raise ValueError(
            "Kolom wajib tidak ditemukan: " + ", ".join(missing_columns)
        )

    original = raw_frame.loc[:, REQUIRED_COLUMNS].copy()
    frame = original.copy()
    raw_names = original["kab_kota"].astype("string")
    frame["kab_kota"] = raw_names.str.strip()
    normalized_names = int(
        (raw_names.notna() & raw_names.ne(frame["kab_kota"])).sum()
    )
    blank_names = int(
        (frame["kab_kota"].isna() | frame["kab_kota"].eq("")).sum()
    )

    missing_by_column = {
        column: int(original[column].isna().sum())
        for column in REQUIRED_COLUMNS
    }
    invalid_numeric_by_column: dict[str, int] = {}
    for column in NUMERIC_COLUMNS:
        converted = pd.to_numeric(original[column], errors="coerce")
        invalid_numeric_by_column[column] = int(
            (original[column].notna() & converted.isna()).sum()
        )
        frame[column] = converted

    invalid_ranges = {
        "ipm": int(
            (frame["ipm"].notna() & ~frame["ipm"].between(0, 100)).sum()
        ),
        "pdrb": int((frame["pdrb"] <= 0).sum()),
        "kemiskinan": int(
            (
                frame["kemiskinan"].notna()
                & ~frame["kemiskinan"].between(0, 100)
            ).sum()
        ),
        "penduduk": int((frame["penduduk"] <= 0).sum()),
        "tahun": int(
            (frame["tahun"].notna() & frame["tahun"].mod(1).ne(0)).sum()
        ),
    }
    duplicate_rows = int(frame.duplicated().sum())
    duplicate_region_year = int(
        frame.duplicated(["kab_kota", "tahun"]).sum()
    )

    outlier_records: list[dict[str, object]] = []
    outlier_counts = {column: 0 for column in VALUE_COLUMNS}
    for _, year_rows in frame.groupby("tahun"):
        for column in VALUE_COLUMNS:
            values = year_rows[column].dropna()
            if len(values) < 4:
                continue
            lower_quartile, upper_quartile = values.quantile([0.25, 0.75])
            spread = upper_quartile - lower_quartile
            if spread == 0:
                continue
            outside = values[
                (values < lower_quartile - 1.5 * spread)
                | (values > upper_quartile + 1.5 * spread)
            ]
            outlier_counts[column] += len(outside)
            for row_index, value in outside.items():
                row = frame.loc[row_index]
                year_value = float(row["tahun"])
                context = (
                    "Nilai lintas wilayah ditinjau per tahun dengan aturan IQR 1.5."
                    if column in {"pdrb", "penduduk"}
                    else "Nilai lintas wilayah ditinjau per tahun dengan aturan IQR 1.5."
                )
                outlier_records.append({
                    "kab_kota": str(row["kab_kota"]),
                    "tahun": (
                        int(year_value)
                        if year_value.is_integer()
                        else year_value
                    ),
                    "indikator": column,
                    "nilai": float(value),
                    "review_status": "needs_manual_source_review",
                    "context": context,
                })

    blocking_issues = []
    if sum(missing_by_column.values()):
        blocking_issues.append("missing")
    if sum(invalid_numeric_by_column.values()):
        blocking_issues.append("invalid_numeric")
    if blank_names:
        blocking_issues.append("blank_region_name")
    if duplicate_rows:
        blocking_issues.append("duplicate_rows")
    if duplicate_region_year:
        blocking_issues.append("duplicate_region_year")
    if sum(invalid_ranges.values()):
        blocking_issues.append("out_of_range")

    frame = frame.sort_values(
        ["tahun", "kab_kota"], kind="mergesort", na_position="last"
    ).reset_index(drop=True)
    quality: dict[str, object] = {
        "rows": len(frame),
        "columns": len(REQUIRED_COLUMNS),
        "missing_by_column": missing_by_column,
        "invalid_numeric_by_column": invalid_numeric_by_column,
        "invalid_ranges": invalid_ranges,
        "duplicate_rows": duplicate_rows,
        "duplicate_region_year": duplicate_region_year,
        "blank_region_names": blank_names,
        "normalized_names": normalized_names,
        "outlier_counts": outlier_counts,
        "outlier_records": outlier_records,
        "blocking_issues": blocking_issues,
        "is_valid": not blocking_issues,
    }
    return frame, quality


def compare_region_names(
    quality: dict[str, object],
    dataset_names: Sequence[str],
    geography_names: Sequence[str],
) -> dict[str, object]:
    dataset_set = set(dataset_names)
    geography_set = set(geography_names)
    missing_from_map = sorted(dataset_set - geography_set)
    extra_in_map = sorted(geography_set - dataset_set)
    quality["missing_from_map"] = missing_from_map
    quality["extra_in_map"] = extra_in_map
    if missing_from_map or extra_in_map:
        quality["blocking_issues"] = [
            *quality["blocking_issues"],
            "region_map_mismatch",
        ]
    quality["is_valid"] = not quality["blocking_issues"]
    return quality


def fit_linear_regression(
    frame: pd.DataFrame,
    target: str,
    predictors: Sequence[str],
) -> dict[str, object]:
    if not predictors:
        raise ValueError("Pilih setidaknya satu variabel prediktor.")
    if target in predictors:
        raise ValueError("Variabel respons tidak boleh menjadi prediktor.")
    if len(set(predictors)) != len(predictors):
        raise ValueError("Variabel prediktor tidak boleh dipilih lebih dari sekali.")

    required = [target, *predictors]
    analysis = frame.dropna(subset=required).copy()
    values = analysis[required].to_numpy(dtype=float)
    finite_rows = np.isfinite(values).all(axis=1)
    analysis = analysis.loc[finite_rows].reset_index(drop=True)
    values = values[finite_rows]
    observation_count = len(analysis)
    predictor_count = len(predictors)
    residual_degrees = observation_count - predictor_count - 1
    if residual_degrees <= 0:
        raise ValueError(
            "Jumlah observasi harus lebih besar daripada jumlah parameter model."
        )

    x_values = values[:, 1:]
    y_values = values[:, 0]
    if np.any(np.std(x_values, axis=0) == 0):
        raise ValueError("Prediktor harus memiliki variasi antarwilayah.")
    if np.std(y_values) == 0:
        raise ValueError("Variabel respons tidak memiliki variasi antarwilayah.")

    design = np.column_stack([np.ones(observation_count), x_values])
    if np.linalg.matrix_rank(design) < design.shape[1]:
        raise ValueError(
            "Prediktor saling bergantung secara linear; pilih kombinasi lain."
        )

    coefficients, _, _, _ = np.linalg.lstsq(design, y_values, rcond=None)
    fitted = design @ coefficients
    residuals = y_values - fitted
    residual_sum_squares = float(residuals @ residuals)
    total_sum_squares = float(
        ((y_values - y_values.mean()) ** 2).sum()
    )
    r_squared = 1 - residual_sum_squares / total_sum_squares
    adjusted_r_squared = 1 - (
        (1 - r_squared)
        * (observation_count - 1)
        / residual_degrees
    )
    rmse = float(np.sqrt(residual_sum_squares / observation_count))

    covariance = (
        residual_sum_squares
        / residual_degrees
        * np.linalg.inv(design.T @ design)
    )
    standard_errors = np.sqrt(np.clip(np.diag(covariance), 0, None))
    t_statistics = np.divide(
        coefficients,
        standard_errors,
        out=np.full_like(coefficients, np.nan),
        where=standard_errors > 0,
    )
    p_values = 2 * stats.t.sf(np.abs(t_statistics), residual_degrees)
    p_values[(standard_errors == 0) & (coefficients != 0)] = 0.0
    critical_t = stats.t.ppf(0.975, residual_degrees)
    confidence_low = coefficients - critical_t * standard_errors
    confidence_high = coefficients + critical_t * standard_errors

    explained_sum_squares = max(total_sum_squares - residual_sum_squares, 0.0)
    if residual_sum_squares == 0:
        f_statistic = float("inf")
        model_p_value = 0.0
    else:
        f_statistic = (
            explained_sum_squares / predictor_count
        ) / (residual_sum_squares / residual_degrees)
        model_p_value = float(
            stats.f.sf(f_statistic, predictor_count, residual_degrees)
        )

    coefficient_rows = [{
        "Variabel": "Konstanta",
        "Koefisien": float(coefficients[0]),
        "SE": float(standard_errors[0]),
        "p-value": float(p_values[0]),
        "CI 95% bawah": float(confidence_low[0]),
        "CI 95% atas": float(confidence_high[0]),
    }]
    coefficient_rows.extend(
        {
            "Variabel": predictor,
            "Koefisien": float(coefficients[index + 1]),
            "SE": float(standard_errors[index + 1]),
            "p-value": float(p_values[index + 1]),
            "CI 95% bawah": float(confidence_low[index + 1]),
            "CI 95% atas": float(confidence_high[index + 1]),
        }
        for index, predictor in enumerate(predictors)
    )
    predictions = analysis[["kab_kota", "tahun"]].copy()
    predictions["aktual"] = y_values
    predictions["estimasi"] = fitted
    predictions["residual"] = residuals
    return {
        "observations": observation_count,
        "residual_degrees": residual_degrees,
        "r_squared": float(r_squared),
        "adjusted_r_squared": float(adjusted_r_squared),
        "rmse": rmse,
        "f_statistic": float(f_statistic),
        "model_p_value": model_p_value,
        "coefficients": coefficient_rows,
        "predictions": predictions,
    }
