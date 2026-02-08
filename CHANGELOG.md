# Changelog

## v1.0.3 — 2026-02-08
- Validator: wrap docstring lines to satisfy Ruff E501 (no behavior change).

## v1.0.2 — 2026-02-08
- Validator: treat column *order* differences as a warning (non-fatal); still errors on missing/extra columns.
- Minor formatting polish in scripts.

## v1.0.1 — 2026-02-08
- Added `scripts/validate_dataset.py` for schema + join integrity checks (with `--strict`).
- Added `scripts/build_views.py` to generate enriched and SFT-ready derived views.
- Added `scripts/write_checksums.py` to produce SHA256 checksums.
- Added `data_dictionary.csv` generated from `docs/data_dictionary.md`.
- Added Ruff config + CI workflow for reproducible validation.

## v1.0.0
- Initial release (synthetic multi-table LLM Ops telemetry dataset).
