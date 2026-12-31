# BPS Jawa Barat publication extracts

The original manual dataset remains archived and is used by the legacy analysis pages as a comparison/fallback source. The main Dashboard uses the validated BPS series described below; BPS observations are not merged into or written over the manual dataset.

## Official publications

| Publication | BPS publication page | Local PDF |
|---|---|---|
| Provinsi Jawa Barat Dalam Angka 2026 (32000.26003; revised 10 March 2026) | https://jabar.bps.go.id/id/publication/2026/02/27/2f027354da10870634aa1648/provinsi-jawa-barat-dalam-angka-2026.html | `data/raw/bps_publications/provinsi-jawa-barat-dalam-angka-2026.pdf` |
| Statistik Daerah Provinsi Jawa Barat 2026 (32000.26039; revised 6 October 2026) | https://jabar.bps.go.id/id/publication/2026/09/28/0df044e45e8771a2d46bd523/statistik-daerah-provinsi-jawa-barat-2026.html | `data/raw/bps_publications/statistik-daerah-provinsi-jawa-barat-2026.pdf` |

The publication numbers, release/revision dates, download links, and PDF hashes are also recorded in `data/provenance_bps_2026.json`.

## Extract and validate

Run from the project root:

```powershell
.\venv\Scripts\python.exe extract_bps_2026.py
```

The extractor verifies each PDF's SHA-256 before reading it. Original PDFs remain in `data/raw/bps_publications`; page-level cell text is preserved in `data/raw/bps_2026`; normalized observations and manual comparisons are written under `data/processed/bps_2026`. Missing source cells remain missing, and malformed values are reported rather than imputed.

The extraction is one-time and local. It does not call the BPS WebAPI, use an API key, schedule synchronization, interpolate, or extrapolate.

## Dashboard status

The dataset in `data/processed/jabar_2021_2025.csv` is unchanged. The main Dashboard uses four BPS priority indicators after verifying their provenance/hash, 27-region coverage, units, periods, and equality with the available manual comparison pairs. Other BPS thematic indicators appear in the Dashboard map/ranking/trend selectors only for periods with 27 numeric observations. The separate BPS publication page remains available. Values flagged for source-format review and cross-publication conflicts are excluded from these visualizations.

The Dashboard summary cards use the 2025 observations: IPM and poverty/population use the BPS provincial rows where supplied; PDRB per capita has no province row in Table 13.2.5, so the province-wide card is explicitly labelled as the arithmetic mean of the 27 kabupaten/kota. Its map and ranking remain regional values. Map/ranking period choices are limited to complete numeric regional coverage; TPT and TPAK are limited to August observations. No data are interpolated, and IPM 2021 is not shown.

The legacy analysis pages continue to use the unchanged manual dataset. The original manual archive and BPS/manual comparison output are retained for audit; no observations are mixed or used to fill one another.

The extracted tables include separate units, periods, and source notes. In particular, PDRB per capita values for 2024 and 2025 are marked preliminary and very preliminary in the source publication, respectively; the IPM table documents a Long Form SP2020 methodology note for 2020–2023; and some table cells are explicitly unavailable.

The extract is a transcription of selected tables, not a complete replacement dataset. Values printed with an unusual decimal point in expenditure Table 11.3 are retained verbatim and flagged; those rows are excluded from numeric dashboard displays pending review.

The current extract also includes:

- Table 4.1.15: villages/subdistricts with school facilities, by level (primary, junior high, senior high, vocational, and university), 2021, 2024, and 2025. The source identifies Podes and notes its village coverage.
- Table 4.2.1: health-facility categories, 2021, 2024, and 2025. Empty/ellipsis cells remain unavailable; the table pages do not show a separate source citation.
- Table 4.3.8: households with access to improved sanitation, 2020–2025.
- Table 4.3.9: households with access to improved drinking water, 2022–2025.

These four tables cover the 27 kabupaten/kota plus the provincial row, and retain the source periods, cell text, and PDF page references. The 4.3.8 and 4.3.9 tables cite Susenas.

Cross-publication overlaps are audited separately in `data/processed/bps_2026/cross_table_overlap_audit.csv`. The audit currently finds 54 overlapping sex-ratio observations between Table 3.1.1 and Appendix 4: 53 equal and one different (Kota Banjar, 2025). The two printed values are retained separately; neither publication is selected as authoritative, and both conflicting observations are excluded from numeric charts/maps pending review.

The full quality-audit report, including coverage gaps and integration recommendations, is in [`BPS_2026_DATA_AUDIT.md`](./BPS_2026_DATA_AUDIT.md).
