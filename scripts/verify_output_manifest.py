#!/usr/bin/env python3
"""Verify csv-data-analyst output-directory closure without modifying it.

The verifier is deliberately independent from the analyzer: it compares files on
disk with the final manifests and checks the extra mode-specific provenance
metadata required for a canonical run. It never creates, deletes, or repairs
analysis files.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


MARKETING_FILES = {
    "marketing_field_mapping.csv",
    "marketing_funnel_metrics.csv",
    "marketing_campaign_performance.csv",
    "marketing_ab_comparison.csv",
    "marketing_analysis_report.md",
}

MODELING_FILES = {
    "modeling_field_mapping.csv",
    "modeling_split_metadata.json",
    "model_metrics.json",
    "feature_importance.csv",
    "modeling_analysis_report.md",
    "modeling_run_metadata.json",
    "model_validation_metrics.json",
    "model_validation_fold_metrics.csv",
    "model_oof_predictions.csv",
}

BIGDATA_FILES = {
    "summary.json",
    "run_metadata.json",
    "bigdata_resource_preflight.json",
    "bigdata_column_profile.csv",
    "bigdata_aggregate_summary.json",
    "bigdata_time_trend.csv",
    "bigdata_analysis_report.md",
    "bigdata_run_metadata.json",
}

FORECAST_FILES = BIGDATA_FILES | {
    "bigdata_forecast_config.json",
    "bigdata_forecast_backtest.csv",
    "bigdata_forecast_rolling_backtest.csv",
    "bigdata_forecast_reliability.json",
    "bigdata_forecast_risk_assessment.json",
    "bigdata_forecast_predictions.csv",
    "bigdata_forecast_report.md",
}

BIGDATA_ONLY_FILES = BIGDATA_FILES - {"summary.json", "run_metadata.json"}
FORECAST_ONLY_FILES = FORECAST_FILES - BIGDATA_FILES


def _read_json(path: Path, errors: list[str]):
    if not path.is_file():
        errors.append(f"missing required metadata: {path.name}")
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"invalid JSON in {path.name}: {exc}")
        return None
    if not isinstance(value, dict):
        errors.append(f"metadata is not a JSON object: {path.name}")
        return None
    return value


def _manifest_names(metadata: dict, key: str, source_name: str, output_dir: Path, errors: list[str]) -> set[str]:
    values = metadata.get(key)
    if not isinstance(values, list):
        errors.append(f"{source_name}.{key} is not a list")
        return set()

    names: set[str] = set()
    for value in values:
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{source_name}.{key} has an invalid path entry: {value!r}")
            continue
        candidate = Path(value)
        if not candidate.is_absolute():
            candidate = output_dir / candidate
        try:
            resolved = candidate.resolve(strict=False)
            resolved.relative_to(output_dir)
        except ValueError:
            errors.append(f"{source_name}.{key} points outside output_dir: {value}")
            continue
        if resolved.name in names:
            errors.append(f"{source_name}.{key} has a duplicate entry: {resolved.name}")
        names.add(resolved.name)
    return names


def _expect_equal(actual: set[str], expected: set[str], label: str, errors: list[str]) -> None:
    extra = sorted(actual - expected)
    missing = sorted(expected - actual)
    if extra or missing:
        errors.append(f"{label} differs: extra={extra}, missing={missing}")


def _check_version_consistency(summary, run_meta, model_meta, bigdata_meta, errors: list[str]) -> None:
    if run_meta is None:
        return
    version = run_meta.get("skill_version")
    upgrade_id = run_meta.get("upgrade_id")
    if not isinstance(version, str) or not version:
        errors.append("run_metadata.json.skill_version is missing")
    if not isinstance(upgrade_id, str) or not upgrade_id:
        errors.append("run_metadata.json.upgrade_id is missing")

    if summary is not None and summary.get("skill_version") != version:
        errors.append("summary.json.skill_version differs from run_metadata.json.skill_version")
    for name, metadata in (("modeling_run_metadata.json", model_meta), ("bigdata_run_metadata.json", bigdata_meta)):
        if metadata is None:
            continue
        if metadata.get("skill_version") != version:
            errors.append(f"{name}.skill_version differs from run_metadata.json.skill_version")
        if metadata.get("upgrade_id") != upgrade_id:
            errors.append(f"{name}.upgrade_id differs from run_metadata.json.upgrade_id")


def verify(output_dir: Path, expected_mode: str | None) -> list[str]:
    errors: list[str] = []
    if not output_dir.exists() or not output_dir.is_dir():
        return [f"output directory does not exist: {output_dir}"]
    output_dir = output_dir.resolve()

    nested_entries = sorted(entry.name for entry in output_dir.iterdir() if not entry.is_file())
    if nested_entries:
        errors.append(f"output_dir contains non-file entries: {nested_entries}")
    actual_files = {entry.name for entry in output_dir.iterdir() if entry.is_file()}

    summary = _read_json(output_dir / "summary.json", errors)
    run_meta = _read_json(output_dir / "run_metadata.json", errors)
    if summary is None or run_meta is None:
        return errors

    summary_files = _manifest_names(summary, "output_files", "summary.json", output_dir, errors)
    run_files = _manifest_names(run_meta, "generated_files", "run_metadata.json", output_dir, errors)
    _expect_equal(actual_files, summary_files, "actual files vs summary.json.output_files", errors)
    _expect_equal(actual_files, run_files, "actual files vs run_metadata.json.generated_files", errors)
    _expect_equal(summary_files, run_files, "summary.json.output_files vs run_metadata.json.generated_files", errors)

    mode = run_meta.get("mode")
    model_meta = None
    bigdata_meta = None
    if mode == "modeling_data_mining" or expected_mode == "modeling":
        model_meta = _read_json(output_dir / "modeling_run_metadata.json", errors)
        if model_meta is not None:
            model_files = _manifest_names(model_meta, "generated_files", "modeling_run_metadata.json", output_dir, errors)
            _expect_equal(model_files, MODELING_FILES, "modeling_run_metadata.json.generated_files", errors)
            if "modeling_status" not in model_meta:
                errors.append("modeling_run_metadata.json.modeling_status is missing")

    if mode == "bigdata_analyst" or expected_mode in {"bigdata", "forecast"}:
        bigdata_meta = _read_json(output_dir / "bigdata_run_metadata.json", errors)
        if bigdata_meta is not None:
            bigdata_files = _manifest_names(bigdata_meta, "generated_files", "bigdata_run_metadata.json", output_dir, errors)
            _expect_equal(bigdata_files, actual_files, "bigdata_run_metadata.json.generated_files", errors)

    _check_version_consistency(summary, run_meta, model_meta, bigdata_meta, errors)

    if expected_mode is None:
        return errors
    if expected_mode == "general":
        if mode != "general":
            errors.append(f"expected general mode, got {mode!r}")
        if actual_files & (MODELING_FILES | BIGDATA_ONLY_FILES | FORECAST_ONLY_FILES):
            errors.append("general mode contains modeling or bigdata products")
    elif expected_mode == "business":
        if mode != "business_analyst":
            errors.append(f"expected business_analyst mode, got {mode!r}")
        if run_meta.get("submode") == "marketing_analyst" or actual_files & MARKETING_FILES:
            errors.append("business mode unexpectedly contains marketing submode products")
    elif expected_mode == "marketing":
        if mode != "business_analyst" or run_meta.get("submode") != "marketing_analyst":
            errors.append(f"expected business_analyst + marketing_analyst, got mode={mode!r}, submode={run_meta.get('submode')!r}")
        _expect_equal(MARKETING_FILES & actual_files, MARKETING_FILES, "marketing required products", errors)
    elif expected_mode == "modeling":
        if mode != "modeling_data_mining":
            errors.append(f"expected modeling_data_mining mode, got {mode!r}")
        _expect_equal(MODELING_FILES & actual_files, MODELING_FILES, "modeling required products", errors)
    elif expected_mode == "bigdata":
        if mode != "bigdata_analyst":
            errors.append(f"expected bigdata_analyst mode, got {mode!r}")
        _expect_equal(actual_files, BIGDATA_FILES, "bigdata expected products", errors)
    elif expected_mode == "forecast":
        if mode != "bigdata_analyst":
            errors.append(f"expected bigdata_analyst forecast mode, got {mode!r}")
        _expect_equal(actual_files, FORECAST_FILES, "forecast expected products", errors)
        if bigdata_meta is not None and bigdata_meta.get("forecast_status") not in {"completed", "not_applicable"}:
            errors.append(f"unexpected forecast_status: {bigdata_meta.get('forecast_status')!r}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify csv-data-analyst output manifest closure")
    parser.add_argument("--output-dir", required=True, help="Existing analysis output directory")
    parser.add_argument("--expected-mode", choices=("general", "business", "marketing", "modeling", "bigdata", "forecast"))
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    errors = verify(output_dir, args.expected_mode)
    if errors:
        print(f"FAIL: output-manifest verification failed for {output_dir}")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"PASS: output-manifest verification passed for {output_dir} (expected_mode={args.expected_mode or 'auto'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
