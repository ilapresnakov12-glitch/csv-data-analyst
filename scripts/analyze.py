"""CSV Data Analyst engine — v1.9.0 (UP-013).

UP-013 changes (v1.9.0):
1. Added forecast applicability risk assessment for bigdata forecast mode.
   - Only runs when --bigdata --forecast --forecast-field <field> enters the
     forecast flow. It adds auditable, recomputable, user-facing risk signals
     that indicate WHEN manual review is needed. It NEVER changes the fixed OLS
     forecast values, training method, or model-selection behavior.
   - Adds one new forecast output file (15 total with bigdata):
     bigdata_forecast_risk_assessment.json.
   - Implements three risk rules (A/B/C) computed only after the historical
     monthly aggregation is complete, reusing the already-computed monthly
     sequence. No second full-table CSV scan, no raw rows kept in memory, no
     sampling substitute for full aggregation.
   - Rule A (rolling_baseline_underperformance): reuses the cross-window
     relative MAE comparison from bigdata_forecast_reliability.json. When >= 2
     complete rolling windows and relative_comparison ==
     linear_higher_mae_than_naive, status=signal; otherwise not_triggered or
     insufficient_evidence (rolling_evidence_insufficient).
   - Rule B (repeating_monthly_pattern_candidate): a candidate hint that the
     fixed linear trend may miss repeating monthly fluctuation. Requires >= 24
     continuous months, each natural month (1-12) appearing >= 2 times, and
     non-zero residual variance. Computes monthly_pattern_share = grouped
     residual explained SS / total residual SS; signal when >= 0.20.
   - Rule C (recent_pattern_change_candidate): a candidate hint that recent
     data may have shifted relative to the prior trend relationship. Requires
     >= 18 continuous months, L = min(6, holdout_periods) with L >= 3, and
     non-zero mean absolute residual. Computes recent_pattern_shift_ratio =
     abs(recent window mean residual - prior window mean residual) / full
     history mean absolute residual; signal when >= 1.50.
   - overall_interpretation is one of reference_only,
     reference_only_insufficient_evidence, manual_review_required. Any signal
     forces manual_review_required. No black-box high/low confidence score.
   - model_selection_performed stays false; risk signals never trigger model
     selection, fallback, forecast override, or forecast interruption.
   - Reports (bigdata_forecast_report.md, bigdata_analysis_report.md) add a
     "预测适用性风险提示" section with overall_interpretation, per-rule status
     and evidence, the fixed-model boundary statement, and the manual-review
     boundary statement.
   - Added RISK-001..005 regression tests and cross-artifact gates (>= 44 total).

UP-012-FIX changes (v1.8.1):
1. Fixed the output-semantics conflict when expanding-window rolling validation
   forms only ONE complete window.
   - v1.8.0 already computed the single window's real diagnostic detail rows
     correctly, but the overall rolling_validation_status was
     not_applicable_insufficient_rolling_windows while each detail row in
     bigdata_forecast_rolling_backtest.csv was still marked status=completed.
     This made users believe multi-window rolling validation had completed.
   - v1.8.1 keeps the real single-window diagnostic evidence (actual values,
     OLS predictions, naive predictions, absolute errors) but explicitly marks
     it as "rolling validation NOT completed, diagnostic only". Each detail row
     status is now not_applicable_insufficient_rolling_windows (never completed)
     when window_count < 2, and each row's notes state in Chinese that:
       (a) this is a real single-window diagnostic detail;
       (b) fewer than 2 complete windows means multi-window rolling validation
           is not applicable;
       (c) this detail must not be used for cross-window stability conclusions
           or model selection.
   - cross_window_summary stays {} and relative_comparison stays
     not_applicable_insufficient_rolling_windows when window_count < 2.
   - Reports (bigdata_forecast_report.md, bigdata_analysis_report.md) now
     clearly distinguish "main forecast completed" from "multi-window rolling
     validation not applicable"; a single window is real diagnostic evidence,
     NOT a multi-window stability validation. No "滚动验证完成/验证通过/模型更优"
     wording is used in the single-window scenario.
   - When window_count >= 2, the v1.8.0 completed behavior and cross-window
     summary logic are unchanged. When window_count == 0, a single stable-schema
     not_applicable placeholder row is written (never completed).
   - Added FORECAST-009 regression test; updated FORECAST-008 (39 total).

UP-012 changes (v1.8.0):
1. Added expanding-window rolling time validation for bigdata forecast mode.
   - Only runs when --bigdata --forecast --forecast-field <field> successfully
     enters the forecast flow (main forecast status == "completed").
   - Builds expanding training windows (12, 15, 18, ... months) from the first
     historical month; each window is followed by a full H-month holdout
     (H = --forecast-holdout-periods). Only complete holdouts are included.
   - Fixed rolling step = 3 months (no new CLI parameter).
   - Each window independently refits the fixed OLS linear trend and uses the
     last training month for the naive baseline. Holdout actuals never
     participate in fitting, feature construction, parameter selection, or
     prediction (no future leakage).
   - Rolling validation status is "completed" when >= 2 complete windows;
     otherwise "not_applicable_insufficient_rolling_windows" with a reason.
   - Holdout periods may overlap across windows (step 3 vs holdout H); this is
     documented. Cross-window aggregate metrics are for stability comparison
     only, NOT independent-sample confidence intervals.
   - Adds 2 new forecast output files (14 total with bigdata):
     bigdata_forecast_rolling_backtest.csv and bigdata_forecast_reliability.json.
   - Rolling validation does NOT auto-select or switch models. Future forecast
     always uses the fixed OLS. Even if the naive baseline is better in rolling
     backtest, the result is recorded honestly without model switching.
   - Added FORECAST-006/007/008 regression tests (38 total).

UP-011-FIX changes (v1.7.1):
1. Fixed main bigdata report: forecast status is now reported honestly.
   - When --forecast is not passed, the report states "未请求预测".
   - When --forecast is passed, the report states forecast requested, status,
     forecast field, and output file names; results are authoritative in
     bigdata_forecast_report.md and structured forecast files.
   - When forecast conditions are insufficient, the report states
     "已尝试但不适用" instead of "未执行".
   - Removed the fixed "时间序列预测：未执行（超出首版范围）" statement.
2. Added generated_file_count to bigdata_run_metadata.json, equal to the
   number of unique files in generated_files (8 without forecast, 12 with).
   Ensured summary.json.output_files, run_metadata.json.generated_files, and
   bigdata_run_metadata.json.generated_files are consistent and self-closing.
3. Distinguished forecast field not found (not_applicable_field_not_found)
   from forecast field present but not numeric (not_applicable_field_not_numeric).
   Both scenarios still generate the 4 stable-schema forecast files with no
   status=completed future predictions.

UP-011 changes (v1.7.0):
1. Added bigdata forecast mode for monthly trend forecasting.
2. New --forecast flag (must be combined with --bigdata).
3. New --forecast-field <field> to specify the numeric field to forecast.
4. New --date-field <field> to optionally specify the date field.
5. New --forecast-horizon <int> for future forecast months (default: 3, range: 1-12).
6. New --forecast-holdout-periods <int> for backtest holdout months (default: 6, range: 3-12).
7. --forecast is mutually exclusive with --business and --modeling.
8. Uses chunked full scan monthly aggregation as input — no full-table CSV read.
9. Fixed OLS linear trend model with naive baseline comparison.
10. Strict time-based holdout validation with no future data leakage.
11. Honest degradation when conditions not met (missing months, insufficient data, etc.).
12. Generates 4 additional forecast output files (12 total with bigdata).
13. Added FORECAST-001/002/003 regression tests (32 total).

UP-010-FIX-2 changes (v1.6.2):
1. Replaced broad except Exception in _parse_date_series() with specific
   TypeError catch for format="mixed" fallback. Unknown/unexpected exceptions
   now raise BigdataDateParseError carrying field_name, stage, and original
   error summary instead of silently returning empty results.
2. In first-chunk type discrimination, BigdataDateParseError aborts the run:
   no summary.json or run_metadata.json are written; bigdata_resource_preflight.json
   is written with preflight_status=failed, failure_stage, failure_field, and
   failure_reason; process exits with non-zero status.
3. In subsequent chunk trend aggregation, BigdataDateParseError aborts the run:
   no partial monthly trends are written; no status=completed output; process
   exits with non-zero status; audit preflight info is left behind.
4. When date parsing succeeds but yields only NaT (no exception), the field
   is correctly classified as categorical — this is distinct from a parser
   exception.
5. Added BIGDATA-004 negative regression test and PACKAGE-001 cleanliness gate.

UP-010-FIX changes (v1.6.1):
1. Added shared _parse_date_series() helper for consistent date recognition
   across first-chunk type inference and per-chunk monthly aggregation.
2. Fixed date field classification: ISO date strings (e.g. 2024-01-15) are now
   correctly recognized as 'date' instead of 'categorical'.
3. Fixed cross-block monthly trend aggregation: bigdata_time_trend.csv now
   contains actual completed monthly rows when date and numeric fields exist.
4. Fixed BIGDATA-001 regression gate: replaced "trend CSV non-empty" with
   strict assertions for date field type, 12-month coverage, exact row counts,
   exact numeric sums, and not_applicable placeholder rejection.
5. Date parsing uses pd.to_datetime(series, errors="coerce", format="mixed")
   with fallback to pd.to_datetime(series, errors="coerce") when format="mixed"
   is unsupported. Numeric fields are classified before date parsing.

UP-010 changes (v1.6.0):
1. Added bigdata_analyst mode for large CSV chunked full scan analysis.
2. New --bigdata flag to activate big data analyst mode.
3. New --chunk-size argument to override default chunk size (default: 50000).
4. --bigdata is mutually exclusive with --business and --modeling.
5. Uses pandas.read_csv(chunksize=...) for memory-efficient processing.
6. Generates 8 structured output files:
   - summary.json, run_metadata.json
   - bigdata_resource_preflight.json
   - bigdata_column_profile.csv
   - bigdata_aggregate_summary.json
   - bigdata_time_trend.csv
   - bigdata_analysis_report.md
   - bigdata_run_metadata.json
7. High-cardinality fields (>5000 distinct values) gracefully degraded.
8. No full-table DataFrame is ever loaded into memory.
9. Added BIGDATA-001/002/003 regression tests (27 total).

UP-009 changes (v1.5.0):
1. Added OOF (out-of-fold) validation within the holdout training partition.
2. Uses StratifiedKFold(shuffle=True, random_state=42) with n_splits_used = min(5, training_minority).
3. Each fold fits preprocessing (median imputation, StandardScaler, OneHotEncoder) on fold training only.
4. Each fold trains LogisticRegression(random_state=42, max_iter=1000, solver=lbfgs).
5. Classification threshold fixed at 0.5; no threshold tuning.
6. Generates 3 new validation files: model_validation_metrics.json,
   model_validation_fold_metrics.csv, model_oof_predictions.csv.
7. Honest degradation: OOF not applicable when base model not completed or training minority < 3.
8. Total modeling output files: 9 (6 base + 3 OOF).
9. Added MODEL-CV-001/002/003 regression tests (23 total).

UP-008-FIX-6 changes (v1.4.6):
1. No changes to analyze.py in this upgrade. This is a strict validator-only
   fix targeting quick_validate.py assertion gate and MODEL-003 SHA-256
   verification. See UP-008-FIX-6_changes.md for details.
   relying on empty key_assertions to indicate pass.
4. Updated MODEL-003 to verify source_file_sha256 is non-empty.
5. Total regression tests: 20 (unchanged from v1.4.4).

UP-008-FIX-4 changes (v1.4.4):
1. Fixed dependency_preflight status truthfulness: unexecuted checks are now
   correctly set to "not_run" instead of "passed". Each check's status reflects
   whether it was actually executed, not a default assumption.
2. Removed packaging dependency: replaced `from packaging import version` with
   standard library `importlib.metadata` and a lightweight major.minor version
   parser. No unregistered third-party dependency is required.
3. Updated MODEL-DEP-001/002 assertions to verify all four check states,
   especially that subsequent unexecuted checks are "not_run".
4. Added MODEL-DEP-003: OneHotEncoder API failure simulation with full preflight
   state verification.
5. Added MODEL-DEP-004: LogisticRegression API failure simulation with full
   preflight state verification.
6. Total regression tests: 20 (18 existing + 2 new dependency failure scenarios).

UP-008-FIX-3 changes (v1.4.3):
1. Added dependency preflight check before modeling: verifies scikit-learn import,
   version (>=1.2,<2.0), OneHotEncoder API, and LogisticRegression API before any
   training, split, preprocessing, or encoder creation.
2. Preflight only runs when modeling mode is explicitly activated with a target field.
   General analysis, business analyst, and marketing analyst modes are unaffected.
3. Preflight failure results in honest degradation: modeling_status=not_applicable,
   all 6 modeling files written with dependency_preflight metadata, no Python stack
   traces, no fabricated model results.
4. Added dependency_preflight object to modeling_run_metadata.json,
   modeling_split_metadata.json, and model_metrics.json with machine-readable
   status for each check.
5. Updated requirements.txt: scikit-learn>=1.0.0 -> scikit-learn>=1.2,<2.0.
6. Updated SKILL.md with dependency preflight documentation.
7. Added MODEL-DEP-001 and MODEL-DEP-002 regression tests (18 total).

UP-008-FIX-2 changes (v1.4.2):
1. Fixed OneHot encoded feature importance mismatch: feature_importance.csv now
   correctly maps each encoded dimension to its actual feature name (e.g.,
   plan_type=basic, plan_type=pro, auto_renew=yes, auto_renew=no) instead of
   using 7 original field names for 9 encoded coefficients.
2. Added encoded_feature_mapping to modeling_split_metadata.json preprocessing,
   providing machine-readable traceability from encoded dimensions to source columns.
3. Added record_type, source_column, feature_level, aggregation_method columns to
   feature_importance.csv, with both encoded_component detail records and
   source_feature_summary summary records.
4. Updated modeling_analysis_report.md to distinguish encoded feature detail from
   source feature summary, with explicit aggregation method documentation.
5. MODEL-003 not_applicable runs now output a single not_applicable placeholder row
   instead of encoded/source records.

UP-008-FIX changes (v1.4.1):
1. Fixed train/test preprocessing boundary leak: split before preprocessing, fit only on
   training set, transform test set only. Added fit_scope: training_only to metadata.
2. Fixed baseline metrics: all baseline metrics now computed on test-set predictions,
   not training-set proportions.
3. Fixed mode metadata consistency: run_metadata.json mode now correctly reflects
   modeling_data_mining when modeling mode is active.
4. Fixed untrained field mapping: when modeling_status is not_applicable, all fields
   have actually_used=no and actual_feature_count=0.
5. Fixed pandas string dtype compatibility: text column detection now handles both
   object dtype and pandas string dtype for parse failure detection.
6. Added reproducibility check: fixed seed 42 produces consistent results across runs.

UP-008 changes (v1.4.0):
1. Added modeling_data_mining mode for binary classification modeling.
2. New --modeling flag and --target-field argument to activate modeling mode.
3. Modeling mode only activates when user explicitly specifies a target field.
4. Implements field mapping, ID exclusion, leakage detection, stratified train/test split
   (random_state=42), LogisticRegression training, and test-set evaluation.
5. Generates 6 new structured output files:
   - modeling_field_mapping.csv
   - modeling_split_metadata.json
   - model_metrics.json
   - feature_importance.csv
   - modeling_analysis_report.md
   - modeling_run_metadata.json
6. Honest degradation: when target field missing, labels not binary, samples insufficient,
   or dependencies unavailable, all modeling files still written with not_applicable status.
7. Extended regression suite from 13 to 16 test cases (added MODEL-001/002/003).

UP-007-FIX-2 changes (v1.3.2):
1. Fixed session_event conversion_value: now uses the same payment_success mask as
   paid_order_amount, so unpaid sessions with positive conversion_value are excluded
   from conversion_value and observed_roas_candidate. Previously, conversion_value
   summed all records in the group regardless of payment status.
2. Fixed quick_validate.py: MKT-003 now performs true field-by-field reconciliation
   from raw CSV, and all regression results are persisted under --output-root with
   12 subdirectories and regression_results.json.
3. Added --output-root support to quick_validate.py for auditable persistent regression.

UP-007-FIX changes (v1.3.1):
1. Fixed marketing campaign performance grouping: paid_order_amount, conversion_value,
   and ad_cost now use the current group DataFrame instead of the full df, so each
   campaign/channel row gets its own independent calculation.
2. Added ad_spend, advertising_spend, media_spend, 广告投放费用 to BUSINESS_FIELD_MAP
   for ad_cost mapping, enabling ROAS calculation for campaign_aggregate data.
3. Fixed session-level core business metrics: when session_event data has session_id
   but no order_id, orders is set to not_applicable with paid_session_count as a
   derived metric. Revenue uses "支付成功会话订单金额"口径 when payment_success and
   order_amount are available.
4. Added marketing_data_grain to run_metadata.json root level for marketing analyst runs.
5. Updated quick_validate.py with independent MKT-003 validation and proper regression coverage.

UP-006-FIX changes (v1.2.6):
1. Fixed non-empty parse failure tracking: _analyze_raw_missing now actually
   computes parse failures by comparing pre-conversion raw values with
   post-conversion results for numeric and date fields. Previously, parse
   failures were always returned as empty {} due to errors="coerce" silently
   converting invalid values to NaN without tracking.
2. Added nonempty_parse_failure_examples to summary.json.data_quality with
   row number, field name, raw text, expected type, and failure reason.
3. Fixed _detect_anomaly_candidates bug: error_val was used instead of
   error_col (line 262), causing UnboundLocalError when CSV has an 'error'
   column and a row triggers IQR outlier detection.
4. Added _get_evidence_value() safe helper for cross-evidence field access
   in anomaly detection, shared by both IQR and negative value branches.
5. Added error column cross-reference to negative value branch (was missing).
6. Updated _write_analysis_report to show effective sample with raw missing
   AND parse failures for all numeric fields.
7. Updated _write_data_quality_report with effective sample column and
   parse failure example details.
8. Updated _write_column_profile with raw_missing, parse_failures, and
   effective_sample columns.
9. Fixed summary.json missing_values to match raw_missing_total.
10. Fixed data quality report suggestion text: no longer recommends generic
    "填充或删除" — instead says to retain original data and confirm with
    business before filling, removing, or adjusting.
11. Added fallback potential_impact for non-KPI fields (e.g., delivery_days)
    — uses "配送时效分析" or "当前无对应 KPI" instead of blank.
UP-007 changes (v1.3.0):
1. Added marketing analyst submode within business_analyst mode.
2. Added marketing trigger detection: funnel stages + campaign/traffic/experiment fields.
3. Added marketing data grain detection: session_event, campaign_aggregate, unsupported.
4. Added marketing field semantic mapping (session_id, campaign, traffic_source, experiment_group,
   add_to_cart, checkout_started, payment_success, order_amount, conversion_value, ad_cost,
   impressions, clicks, conversions).
5. Added five structured marketing output files:
   - marketing_field_mapping.csv
   - marketing_funnel_metrics.csv
   - marketing_campaign_performance.csv
   - marketing_ab_comparison.csv
   - marketing_analysis_report.md
6. Added session-level amount rules: paid-only accumulation, negative amount retention,
   unpaid positive amount alerts, conversion_value vs revenue distinction.
7. Added causal boundary enforcement: no statistical tests, observational_only evidence,
   not_supported causal conclusions.
8. run_metadata.json now includes submode field when marketing_analyst is active.
9. All five marketing files appear in summary.json, run_metadata.json, and report manifests.
10. No supplementary_analysis_report.md or other unregistered files.


UP-006 changes (v1.2.5):
1. Fixed raw missing value semantics: text 'None', 'NULL', 'N/A', 'NaN', '-' are
   NOT treated as missing. Only truly empty cells (or whitespace-only) count as
   raw missing. Raw text values are preserved for analysis.
2. Separated raw empty stats from non-empty parse failures in data quality reports.
3. Added anomaly candidate detection with IQR-based numeric outlier detection,
   negative business value flagging, and cross-evidence from issue_type/reason/error fields.
4. Added structured data_quality object to summary.json with raw_missing_total,
   raw_missing_by_column, nonempty_parse_failures, duplicate_rows,
   anomaly_candidate_count, anomaly_detection_methods, anomaly_candidate_examples.
5. Added source file SHA-256 to run_metadata.json.
6. Fixed chart CJK font handling: runtime font detection with fallback chain;
   if no CJK font available, charts use full English labels (no boxes/garbled text).
7. Fixed report evidence boundaries: no "偏高"/"偏低" judgments without external
   benchmarks; anomaly candidates are clearly labeled as candidates, not errors.
8. Added effective sample size and denominator documentation for statistics
   involving fields with missing values.
9. quick_validate.py updated for v1.2.5 with text-None-not-missing check.

UP-005-FIX-GENERAL changes (v1.2.4):
1. Moved _write_business_rule_check call inside is_business_mode branch.
2. General mode no longer generates or registers business_rule_check.csv.
3. General mode output files remain at 8 (no business files).
4. business_rule_result is still computed and stored in summary.json
   regardless of mode (business_rule_status remains not_applicable).
5. All business_analyst mode behavior preserved unchanged.

UP-005-FIX changes (v1.2.3):
1. Fixed _write_business_rule_check to always generate business_rule_check.csv
   with proper summary/detail structure, even when rule is not_applicable.
2. business_rule_check.csv now uses shared business_rule_result for summary
   metadata, ensuring consistency across CSV, JSON, and reports.
3. business_analysis_report.md now dynamically lists only files that actually
   exist in the output directory.
4. Added record_type, record_index, base_amount, discount_value fields to
   business_rule_check.csv for machine-readable structured delivery.
5. All output manifests (summary.json, run_metadata.json) and reports now
   share a single source of truth for business rule results.

UP-005 changes (v1.2.2):
1. Added discount semantic detection: discount_amount vs discount_rate vs ambiguous.
2. Fixed business rule to use correct formula based on discount semantic:
   - discount_amount: base_amount - discount_amount
   - discount_rate: base_amount * (1 - discount_rate)
   - ambiguous/both: not_applicable (needs business confirmation)
3. Added base_amount_source priority: order_original_price > quantity * unit_price.
4. Added new business field mappings: order_original_price, unit_price, discount_amount, discount_rate.
5. Added rule_status, discount_semantic, base_amount_source, formula fields to business rule output.
6. Business rule check is now a "candidate consistency check", not a data error detection.
7. Updated reports to clearly state discount semantic and formula used.
8. Updated summary.json business_rule fields with new structure.

UP-004-FIX changes (v1.2.1):
1. Fixed summary.json output_files to include ALL generated files including
   summary.json itself and run_metadata.json (complete closure).
2. Fixed run_metadata.json generated_files to match summary.json output_files
   exactly (same set of files).
3. Added run_metadata.json fields: generated_file_count, all_output_files_exist,
   output_directory for direct verification.
4. All output_files lists are now built by scanning the output directory after
   all files are written, then rewriting both manifests with the complete list.
5. No duplicate paths, no non-existent paths, no paths outside output directory.

UP-004 changes (v1.2.0):
1. Added business analyst mode with field semantic mapping layer.
2. Added business KPI calculation (orders, customers, revenue, cost, gross profit,
   gross margin, avg order value, return rate, marketing ROI candidate, repeat/churn label ratios).
3. Added time trend analysis (monthly, with MoM change).
4. Added dimension breakdown (region, channel, product category, customer segment, marketing source).
5. Added revenue decline contribution analysis.
6. Added new business output files:
   - business_analysis_report.md
   - business_kpi_summary.json
   - metric_dictionary.csv
   - business_field_mapping.csv
   - monthly_business_metrics.csv
   - dimension_breakdown.csv
   - business_contribution_analysis.csv
   - run_metadata.json
7. Updated summary.json to include business output files when in business mode.
8. Added auto-detection of business data based on field names.
9. Preserved all v1.1.2 general analysis capabilities.

UP-003 changes (v1.1.2):
1. Fixed _detect_date_column to avoid misclassifying numeric columns as dates.
2. Fixed summary.json output_files to include ALL generated files.

UP-001 changes (v1.1.0):
1. Field type priority: date -> numeric -> categorical (not name-only).
2. order_date is recognized as date/datetime, excluded from categorical stats/charts.
3. High-cardinality warning restricted to categorical/text/ID-like fields only.
4. Numeric fields with many distinct values use "continuous variable" description.
5. Categorical charts cover product, channel, region, customer_type; exclude order_date.
6. Time series includes revenue; aggregation semantics documented (daily value vs aggregate).
7. "Primary key" -> "inferred composite key" / "suspected business key" with caution.
8. Business rule check: revenue approx units x unit_price x (1 - discount_pct).
9. Chart field coverage section in report.
10. Report ends with: deterministic conclusions, candidate conclusions, items needing business confirmation.

UP-001-FIX changes (v1.1.1):
11. Structured output files generated when --output-dir is specified.
"""

import csv
import hashlib
import json
import math
import os
import re
import sys
import time
import warnings
from collections import OrderedDict
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

# v1.4.0 - scikit-learn for modeling
try:
    from sklearn.model_selection import train_test_split
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score
    from sklearn.preprocessing import StandardScaler
    _SKLEARN_AVAILABLE = True
except ImportError:
    _SKLEARN_AVAILABLE = False

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)

# v1.2.5 - CJK font detection for charts
_CJK_FONT_AVAILABLE = None
_CJK_FONT_NAME = None


def _detect_cjk_font():
    """Detect available CJK font at runtime. Sets matplotlib font globally.

    Returns (available: bool, font_name: str).
    If no CJK font is found, returns (False, None) and charts will use
    English labels as fallback.
    """
    global _CJK_FONT_AVAILABLE, _CJK_FONT_NAME
    if _CJK_FONT_AVAILABLE is not None:
        return _CJK_FONT_AVAILABLE, _CJK_FONT_NAME

    # Priority list of CJK fonts to try
    cjk_fonts = [
        "PingFang SC", "PingFang TC", "STHeiti", "Heiti SC",
        "Microsoft YaHei", "SimHei", "WenQuanYi Micro Hei",
        "Noto Sans CJK SC", "Noto Sans CJK", "Source Han Sans SC",
        "AR PL UMing CN", "AR PL UKai CN", "Droid Sans Fallback",
        "Apple LiGothic", "Apple LiSung", "Hiragino Sans GB",
        "STSong", "STKaiti", "FangSong", "KaiTi", "SimSun",
    ]

    try:
        from matplotlib.font_manager import FontProperties, findfont, fontManager
        # Try each font
        for font_name in cjk_fonts:
            try:
                fp = FontProperties(family=font_name)
                font_path = findfont(fp, fallback_to_default=False)
                if font_path and "DejaVu" not in font_path and "default" not in font_path.lower():
                    _CJK_FONT_AVAILABLE = True
                    _CJK_FONT_NAME = font_name
                    plt.rcParams["font.family"] = font_name
                    plt.rcParams["axes.unicode_minus"] = False
                    return True, font_name
            except Exception:
                continue

        # Fallback: search all available fonts for CJK support
        for font in fontManager.ttflist:
            try:
                if any(kw in font.name for kw in ["CJK", "Hei", "Song", "Ming", "Fang",
                                                   "Kai", "YaHei", "PingFang", "Noto Sans",
                                                   "WenQuanYi", "Droid Sans"]):
                    _CJK_FONT_AVAILABLE = True
                    _CJK_FONT_NAME = font.name
                    plt.rcParams["font.family"] = font.name
                    plt.rcParams["axes.unicode_minus"] = False
                    return True, font.name
            except Exception:
                continue
    except Exception:
        pass

    _CJK_FONT_AVAILABLE = False
    _CJK_FONT_NAME = None
    return False, None


# v1.2.6 - Anomaly candidate detection (fixed error_col bug)

def _get_evidence_value(df, idx, col):
    """Safely get a non-empty evidence value from a column at a given index.

    Returns the stripped string value, or None if the column doesn't exist,
    the value is empty/NaN, or is a known placeholder ('none', 'nan').
    """
    if col is None:
        return None
    try:
        val = df.loc[idx, col]
        if pd.isna(val):
            return None
        sval = str(val).strip()
        if not sval or sval.lower() in ("none", "nan", ""):
            return None
        return sval
    except (KeyError, IndexError, TypeError):
        return None


def _detect_anomaly_candidates(df, numeric_fields, categorical_fields):
    """Detect anomaly candidates in the data.

    Uses IQR-based outlier detection for numeric fields, flags negative
    business values, and cross-references with issue_type/reason/error fields.

    Returns a dict with:
      - anomaly_candidate_count: int
      - anomaly_detection_methods: list of str
      - anomaly_candidates: list of dict (up to 100)
    """
    candidates = []
    methods_used = set()
    issue_col = None
    reason_col = None
    error_col = None

    # Find issue/reason/error columns
    for col in df.columns:
        col_norm = _normalize_column(col)
        if col_norm in ("issue_type", "issue", "problem"):
            issue_col = col
        if col_norm in ("reason", "cause"):
            reason_col = col
        if col_norm in ("error", "error_type", "error_code"):
            error_col = col

    # IQR-based outlier detection for numeric fields
    for col in numeric_fields:
        numeric_vals = pd.to_numeric(df[col], errors="coerce")
        valid = numeric_vals.dropna()
        if len(valid) < 8:
            methods_used.add(f"IQR: {col} (样本不足 {len(valid)} < 8，无法可靠判断)")
            continue
        q1 = valid.quantile(0.25)
        q3 = valid.quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            methods_used.add(f"IQR: {col} (IQR=0，无离散度，无法检测异常)")
            continue
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        method_name = f"IQR: {col} (Q1={q1:.2f}, Q3={q3:.2f}, IQR={iqr:.2f}, 下限={lower:.2f}, 上限={upper:.2f})"
        methods_used.add(method_name)
        for idx in valid.index:
            val = valid[idx]
            if val < lower or val > upper:
                row_num = int(idx) + 2  # CSV row (header=1, data starts at 2)
                candidate = {
                    "row": row_num,
                    "field": col,
                    "value": float(val),
                    "rule": f"IQR outlier: outside [{lower:.2f}, {upper:.2f}]",
                    "level": "candidate",
                    "evidence": "",
                    "potential_impact": "",
                }
                # Cross-reference with issue/reason/error columns using safe helper
                evidence_parts = []
                issue_val = _get_evidence_value(df, idx, issue_col)
                if issue_val:
                    evidence_parts.append(f"问题类型: {issue_val}")
                reason_val = _get_evidence_value(df, idx, reason_col)
                if reason_val:
                    evidence_parts.append(f"原因: {reason_val}")
                error_val = _get_evidence_value(df, idx, error_col)
                if error_val:
                    evidence_parts.append(f"错误: {error_val}")
                if evidence_parts:
                    candidate["evidence"] = "; ".join(evidence_parts)
                    candidate["level"] = "flagged"
                # Determine potential impact
                col_lower = col.lower()
                impact_parts = []
                if "revenue" in col_lower or "收入" in col_lower or "销售额" in col_lower:
                    impact_parts.append("收入")
                if "cost" in col_lower or "成本" in col_lower:
                    impact_parts.append("成本")
                if "profit" in col_lower or "利润" in col_lower:
                    impact_parts.append("利润")
                if "price" in col_lower or "单价" in col_lower or "原价" in col_lower:
                    impact_parts.append("客单价")
                if "quantity" in col_lower or "数量" in col_lower or "units" in col_lower:
                    impact_parts.append("销量")
                if "delivery" in col_lower or "配送" in col_lower or "时效" in col_lower:
                    impact_parts.append("配送时效分析")
                if not impact_parts:
                    impact_parts.append("当前无对应 KPI")
                if impact_parts:
                    candidate["potential_impact"] = "、".join(impact_parts)
                candidates.append(candidate)

    # Negative business value flagging
    business_value_cols = [col for col in numeric_fields if any(
        kw in _normalize_column(col) for kw in [
            "revenue", "收入", "销售额", "净收入",
            "cost", "成本", "profit", "利润",
            "price", "单价", "原价", "金额",
            "quantity", "数量", "units",
        ]
    )]
    for col in business_value_cols:
        numeric_vals = pd.to_numeric(df[col], errors="coerce")
        for idx in numeric_vals.index:
            val = numeric_vals[idx]
            if pd.notna(val) and val < 0:
                row_num = int(idx) + 2
                # Check if already flagged by IQR
                already_flagged = any(
                    c["row"] == row_num and c["field"] == col
                    for c in candidates
                )
                if not already_flagged:
                    candidate = {
                        "row": row_num,
                        "field": col,
                        "value": float(val),
                        "rule": "负值业务字段",
                        "level": "candidate",
                        "evidence": "",
                        "potential_impact": "",
                    }
                    # Cross-reference using safe helper
                    evidence_parts = []
                    issue_val = _get_evidence_value(df, idx, issue_col)
                    if issue_val:
                        evidence_parts.append(f"问题类型: {issue_val}")
                    reason_val = _get_evidence_value(df, idx, reason_col)
                    if reason_val:
                        evidence_parts.append(f"原因: {reason_val}")
                    error_val = _get_evidence_value(df, idx, error_col)
                    if error_val:
                        evidence_parts.append(f"错误: {error_val}")
                    if evidence_parts:
                        candidate["evidence"] = "; ".join(evidence_parts)
                        candidate["level"] = "flagged"
                    col_lower = col.lower()
                    impact_parts = []
                    if "revenue" in col_lower or "收入" in col_lower or "销售额" in col_lower:
                        impact_parts.append("收入")
                    if "cost" in col_lower or "成本" in col_lower:
                        impact_parts.append("成本")
                    if "profit" in col_lower or "利润" in col_lower:
                        impact_parts.append("利润")
                    if "price" in col_lower or "单价" in col_lower or "原价" in col_lower:
                        impact_parts.append("客单价")
                    if "quantity" in col_lower or "数量" in col_lower or "units" in col_lower:
                        impact_parts.append("销量")
                    if not impact_parts:
                        impact_parts.append("当前无对应 KPI")
                    if impact_parts:
                        candidate["potential_impact"] = "、".join(impact_parts)
                    candidates.append(candidate)

    # Sort by row number
    candidates.sort(key=lambda x: (x["row"], x["field"]))

    # Limit to 100 examples
    candidates_limited = candidates[:100]

    methods_list = sorted(methods_used)

    return {
        "anomaly_candidate_count": len(candidates),
        "anomaly_detection_methods": methods_list,
        "anomaly_candidates": candidates_limited,
    }


# v1.2.6 - Raw missing value analysis with non-empty parse failure tracking

# v1.4.1 - pandas string dtype compatible empty string check

def _is_empty_string(val):
    """Check if a value is an empty or whitespace-only string.
    
    Compatible with both object dtype and pandas StringDtype.
    """
    if isinstance(val, str):
        return val.strip() == ""
    # pandas StringDtype values may be pd.StringDtype types
    try:
        s = str(val)
        return s.strip() == "" or s == "<NA>"
    except Exception:
        return False


def _analyze_raw_missing(df, pre_conversion_missing=None, numeric_fields=None,
                         date_col=None, raw_df=None):
    """Analyze raw missing values and non-empty parse failures.

    Only truly empty cells (NaN, None, or whitespace-only strings after strip)
    count as raw missing. Text values like 'None', 'NULL', 'N/A', 'NaN', '-'
    are NOT treated as missing.

    For numeric and date fields, non-empty values that cannot be parsed as
    their expected type are counted as non-empty parse failures.

    Args:
      df: Post-conversion DataFrame (pandas may have coerced values)
      pre_conversion_missing: dict {col: count} from before pandas NaN conversion
      numeric_fields: list of numeric column names
      date_col: name of date column (if any)
      raw_df: Original DataFrame with raw string values before type conversion

    Returns:
      raw_missing_total: int
      raw_missing_by_column: dict {col: count}
      nonempty_parse_failures: dict {col: count}
      nonempty_parse_failure_examples: list of dict (up to 100)
    """
    if pre_conversion_missing is not None:
        raw_missing_total = sum(pre_conversion_missing.values())
        raw_missing_by_column = dict(pre_conversion_missing)
    else:
        raw_missing_total = 0
        raw_missing_by_column = {}
        for col in df.columns:
            col_missing = 0
            for idx in df.index:
                val = df.loc[idx, col]
                if pd.isna(val):
                    col_missing += 1
                elif _is_empty_string(val):
                    col_missing += 1
            if col_missing > 0:
                raw_missing_by_column[col] = col_missing
                raw_missing_total += col_missing

    nonempty_parse_failures = {}
    nonempty_parse_failure_examples = []

    # Determine which fields need parse failure checking
    parse_check_fields = set()
    if numeric_fields:
        parse_check_fields.update(numeric_fields)
    if date_col:
        parse_check_fields.add(date_col)

    if raw_df is not None and parse_check_fields:
        for col in parse_check_fields:
            if col not in raw_df.columns:
                continue
            failures = []
            for idx in raw_df.index:
                raw_val = raw_df.loc[idx, col]
                # Skip if raw value is empty/whitespace-only (already counted as raw missing)
                if pd.isna(raw_val) or _is_empty_string(raw_val):
                    continue
                # Check if the post-conversion value is NaN (parse failure)
                post_val = df.loc[idx, col] if idx in df.index else None
                if post_val is None or (isinstance(post_val, float) and np.isnan(post_val)):
                    expected_type = "numeric" if col in (numeric_fields or []) else "date"
                    failures.append({
                        "row": int(idx) + 2,  # CSV row (header=1, data starts at 2)
                        "field": col,
                        "raw_text": str(raw_val),
                        "expected_type": expected_type,
                        "reason": f"无法解析为{expected_type}类型"
                    })
            if failures:
                nonempty_parse_failures[col] = len(failures)
                nonempty_parse_failure_examples.extend(failures)

    # Limit examples to 100
    nonempty_parse_failure_examples = nonempty_parse_failure_examples[:100]

    return raw_missing_total, raw_missing_by_column, nonempty_parse_failures, nonempty_parse_failure_examples


def _compute_effective_sample_size(total_rows, raw_missing_count, parse_fail_count=0):
    """Compute effective sample size for a field.

    Effective sample = total_rows - raw_missing - parse_failures
    """
    return total_rows - raw_missing_count - parse_fail_count

SKILL_VERSION = "1.0.0"
UPGRADE_ID = "OSS-1.0.0"

# Public release metadata. Natural-language routing and delivery-boundary
# validation are defined in SKILL.md and verify_output_manifest.py.

# v1.4.6 - No changes to analyze.py (validator-only fix)
import sys as _sys
import importlib as _importlib

# v1.9.1 (UP-013-FIX): Fixed-size streaming read for SHA-256. Big-data inputs
# may be very large, so the hash is computed by reading at most this many bytes
# per iteration instead of loading the whole file into memory at once.
_SHA256_STREAM_CHUNK_BYTES = 64 * 1024  # 64 KiB


def _compute_file_sha256(file_path):
    """Compute SHA-256 of a file safely using fixed-size streaming reads.

    Reads the file in fixed-size chunks (at most 64 KiB per iteration) so that
    very large big-data inputs are never loaded fully into memory. Returns the
    hex digest string, or empty string if the file does not exist or cannot be
    read. Used by all modeling branches (both success and not_applicable) to
    ensure consistent source_file_sha256 in metadata.
    """
    if not file_path or not os.path.exists(file_path):
        return ""
    try:
        h = hashlib.sha256()
        with open(file_path, "rb") as f:
            while True:
                block = f.read(_SHA256_STREAM_CHUNK_BYTES)
                if not block:
                    break
                h.update(block)
        return h.hexdigest()
    except Exception:
        return ""


def _parse_sklearn_version(ver_str):
    """Parse scikit-learn version string into a (major, minor) tuple.

    Uses only standard library string parsing. Returns None if the version
    string cannot be safely parsed.
    """
    if not ver_str or not isinstance(ver_str, str):
        return None
    try:
        parts = ver_str.split(".")
        major = int(parts[0])
        minor = int(parts[1]) if len(parts) > 1 else 0
        return (major, minor)
    except (ValueError, IndexError):
        return None


def _check_sklearn_version_satisfied(ver_str):
    """Check if scikit-learn version satisfies >=1.2,<2.0 using only stdlib.

    Returns True if satisfied, False if not, None if unparseable.
    """
    parsed = _parse_sklearn_version(ver_str)
    if parsed is None:
        return None
    major, minor = parsed
    if major < 1:
        return False
    if major == 1 and minor < 2:
        return False
    if major >= 2:
        return False
    return True


def _dependency_preflight():
    """Run dependency preflight checks for modeling mode.

    Checks:
    1. scikit-learn module import
    2. scikit-learn version >=1.2,<2.0
    3. OneHotEncoder(handle_unknown='ignore', sparse_output=False) instantiation
    4. LogisticRegression(random_state=42, max_iter=1000, solver='lbfgs') instantiation

    All checks start as "not_run". Only actually executed checks are updated.
    Returns a dict with machine-readable preflight results.
    """
    result = {
        "status": "passed",
        "scikit_learn_required": ">=1.2,<2.0",
        "scikit_learn_version": None,
        "python_version": _sys.version.split()[0],
        "import_check": "not_run",
        "version_check": "not_run",
        "onehot_api_check": "not_run",
        "logistic_regression_api_check": "not_run",
        "failure_reason": "",
    }

    # Check 1: Import
    try:
        import sklearn
        result["scikit_learn_version"] = sklearn.__version__
        result["import_check"] = "passed"
    except ImportError:
        result["status"] = "not_applicable"
        result["import_check"] = "failed"
        result["failure_reason"] = (
            "scikit-learn 未安装，无法执行模型训练。"
            "支持范围: >=1.2,<2.0。"
            "请由 WorkBuddy 环境管理员安装或升级依赖后重试。"
        )
        return result

    # Check 2: Version (stdlib only, no packaging dependency)
    ver = result["scikit_learn_version"]
    satisfied = _check_sklearn_version_satisfied(ver)
    if satisfied is True:
        result["version_check"] = "passed"
    elif satisfied is False:
        result["status"] = "not_applicable"
        result["version_check"] = "failed"
        result["failure_reason"] = (
            f"scikit-learn 版本 {ver} 不满足支持范围 >=1.2,<2.0。"
            f"请由 WorkBuddy 环境管理员升级依赖后重试。"
        )
        return result
    else:
        result["status"] = "not_applicable"
        result["version_check"] = "failed"
        result["failure_reason"] = (
            f"scikit-learn 版本 {ver} 无法解析。"
            f"支持范围: >=1.2,<2.0。"
            f"请由 WorkBuddy 环境管理员安装或升级依赖后重试。"
        )
        return result

    # Check 3: OneHotEncoder API
    try:
        from sklearn.preprocessing import OneHotEncoder
        ohe = OneHotEncoder(handle_unknown='ignore', sparse_output=False)
        result["onehot_api_check"] = "passed"
    except Exception as e:
        result["status"] = "not_applicable"
        result["onehot_api_check"] = "failed"
        result["failure_reason"] = (
            f"OneHotEncoder(handle_unknown='ignore', sparse_output=False) 实例化失败。"
            f"当前 scikit-learn 版本: {ver}，支持范围: >=1.2,<2.0。"
            f"请由 WorkBuddy 环境管理员安装或升级依赖后重试。"
        )
        return result

    # Check 4: LogisticRegression API
    try:
        from sklearn.linear_model import LogisticRegression
        lr = LogisticRegression(random_state=42, max_iter=1000, solver='lbfgs')
        result["logistic_regression_api_check"] = "passed"
    except Exception as e:
        result["status"] = "not_applicable"
        result["logistic_regression_api_check"] = "failed"
        result["failure_reason"] = (
            f"LogisticRegression(random_state=42, max_iter=1000, solver='lbfgs') 实例化失败。"
            f"当前 scikit-learn 版本: {ver}，支持范围: >=1.2,<2.0。"
            f"请由 WorkBuddy 环境管理员安装或升级依赖后重试。"
        )
        return result

    return result


# Business field semantic mapping
BUSINESS_FIELD_MAP = {
    "订单id": "order_id", "订单编号": "order_id", "order_id": "order_id",
    "order id": "order_id", "orderid": "order_id",
    "客户id": "customer_id", "客户编号": "customer_id", "customer_id": "customer_id",
    "customer id": "customer_id", "customerid": "customer_id",
    "订单日期": "order_date", "下单日期": "order_date", "日期": "order_date",
    "order_date": "order_date", "date": "order_date",
    "净收入": "revenue", "销售额": "revenue", "销售收入": "revenue",
    "revenue": "revenue", "net_revenue": "revenue", "sales_amount": "revenue",
    "数量": "quantity", "销量": "quantity", "quantity": "quantity", "units": "quantity",
    "总成本": "total_cost", "成本": "total_cost", "cost": "total_cost",
    "total_cost": "total_cost",
    "毛利润": "gross_profit", "gross_profit": "gross_profit",
    "gross profit": "gross_profit",
    "营销费用": "marketing_cost", "广告成本": "marketing_cost",
    "marketing_cost": "marketing_cost", "ad_cost": "marketing_cost",
    "advertising_cost": "marketing_cost",
    "地区": "region", "区域": "region", "region": "region",
    "城市": "city", "city": "city",
    "销售渠道": "channel", "渠道": "channel", "channel": "channel",
    "sales_channel": "channel",
    "产品类别": "product_category", "品类": "product_category",
    "product_category": "product_category", "category": "product_category",
    "客户分层": "customer_segment", "客户类型": "customer_segment",
    "customer_segment": "customer_segment", "customer_type": "customer_segment",
    "营销来源": "marketing_source", "流量来源": "marketing_source",
    "marketing_source": "marketing_source", "source": "marketing_source",
    "是否退货": "returned", "退货标记": "returned",
    "returned": "returned", "is_returned": "returned",
    "未来30天是否复购": "repeat_30d", "是否复购": "repeat_30d",
    "repeat_30d": "repeat_30d", "is_repeat": "repeat_30d",
    "未来30天是否流失": "churn_30d", "是否流失": "churn_30d",
    "churn_30d": "churn_30d", "is_churn": "churn_30d",
    "订单原价": "order_original_price", "原价": "order_original_price",
    "order_original_price": "order_original_price",
    "original_price": "order_original_price", "list_price": "order_original_price",
    "含税单价": "unit_price", "单价": "unit_price",
    "unit_price": "unit_price", "price": "unit_price",
    "折扣金额": "discount_amount", "优惠金额": "discount_amount",
    "discount_amount": "discount_amount", "discount_value": "discount_amount",
    "coupon_amount": "discount_amount",
    "折扣率": "discount_rate", "折扣比例": "discount_rate",
    "discount_rate": "discount_rate", "discount_pct": "discount_rate",
    "discount_percent": "discount_rate",

    # v1.3.0 - Marketing field mappings
    "session_id": "session_id", "会话id": "session_id", "访问会话": "session_id",
    "session_time": "session_time", "访问时间": "session_time", "访问日期": "session_time",
    "campaign": "campaign", "营销活动": "campaign", "活动名称": "campaign",
    "traffic_source": "traffic_source", "流量来源": "traffic_source",
    "experiment_group": "experiment_group", "实验组": "experiment_group",
    "a-b组": "experiment_group", "ab组": "experiment_group",
    "add_to_cart": "add_to_cart", "是否加购": "add_to_cart",
    "checkout_started": "checkout_started", "是否发起结算": "checkout_started",
    "payment_success": "payment_success", "是否支付": "payment_success",
    "支付成功": "payment_success",
    "order_amount": "order_amount", "订单金额": "order_amount",
    "conversion_value": "conversion_value", "转化价值": "conversion_value",
    "ad_cost": "ad_cost", "广告成本": "ad_cost", "广告花费": "ad_cost",
    "广告投放费用": "ad_cost", "ad_spend": "ad_cost", "advertising_spend": "ad_cost",
    "media_spend": "ad_cost",
    "impressions": "impressions", "曝光": "impressions",
    "clicks": "clicks", "点击": "clicks",
    "conversions": "conversions", "转化": "conversions",
}

BUSINESS_SEMANTIC_NAMES = {
    "order_id": "订单标识", "customer_id": "客户标识", "order_date": "日期",
    "revenue": "收入", "quantity": "数量", "total_cost": "总成本",
    "gross_profit": "毛利润", "marketing_cost": "营销费用",
    "region": "地区", "city": "城市", "channel": "销售渠道",
    "product_category": "产品类别", "customer_segment": "客户分层",
    "marketing_source": "营销来源", "returned": "是否退货",
    "repeat_30d": "复购标签", "churn_30d": "流失标签",
    "order_original_price": "订单原价", "unit_price": "单位价格",
    "discount_amount": "折扣金额", "discount_rate": "折扣率",

    # v1.3.0 - Marketing semantic names
    "session_id": "会话ID", "session_time": "访问时间",
    "campaign": "营销活动", "traffic_source": "流量来源",
    "experiment_group": "实验组",
    "add_to_cart": "是否加购", "checkout_started": "是否发起结算",
    "payment_success": "是否支付",
    "order_amount": "订单金额", "conversion_value": "转化价值",
    "ad_cost": "广告成本",
    "impressions": "曝光", "clicks": "点击", "conversions": "转化",
}

BUSINESS_TRIGGER_KEYWORDS = [
    "业务分析", "经营分析", "业务指标", "销售分析",
    "收入", "成本", "利润", "roi", "渠道", "地区",
    "产品", "订单", "客户", "管理报告", "经营报告", "业务复盘",

    # v1.3.0 - Marketing trigger keywords
    "营销漏斗", "投放分析", "活动效果", "渠道转化",
    "广告效果", "a/b 测试", "ab测试", "实验组",
]

BUSINESS_TRIGGER_FIELDS = {
    "order_id", "customer_id", "order_date", "revenue", "total_cost",
    "gross_profit", "marketing_cost", "region", "channel",
    "product_category", "customer_segment",

    # v1.3.0 - Marketing trigger fields
    "session_id", "campaign", "traffic_source", "experiment_group",
    "add_to_cart", "checkout_started", "payment_success",
    "order_amount", "conversion_value", "ad_cost",
    "impressions", "clicks", "conversions",
}


# Helper: detect business mode

def _detect_business_mode(df, user_intent=""):
    """Detect if data has business semantics and user intent suggests business analysis."""
    intent_lower = user_intent.lower()
    for kw in BUSINESS_TRIGGER_KEYWORDS:
        if kw in intent_lower:
            return True, "user_intent"
    matched_semantics = set()
    for col in df.columns:
        col_norm = col.strip().lower().replace(" ", "_").replace("\u3000", "_")
        if col_norm in BUSINESS_FIELD_MAP:
            matched_semantics.add(BUSINESS_FIELD_MAP[col_norm])
    business_fields = matched_semantics & BUSINESS_TRIGGER_FIELDS
    if len(business_fields) >= 3:
        return True, "auto_detected"
    return False, ""


def _normalize_column(col):
    """Normalize column name for matching."""
    return col.strip().lower().replace(" ", "_").replace("\u3000", "_")


def _build_field_mapping(df):
    """Build business field mapping from dataframe columns."""
    mapping = []
    for col in df.columns:
        col_norm = _normalize_column(col)
        if col_norm in BUSINESS_FIELD_MAP:
            semantic = BUSINESS_FIELD_MAP[col_norm]
            mapping.append({
                "business_semantic": BUSINESS_SEMANTIC_NAMES.get(semantic, semantic),
                "source_column": col,
                "match_method": "exact_match",
                "data_type": str(df[col].dtype),
                "available": True,
                "notes": ""
            })
        else:
            matched = False
            for key, sem in BUSINESS_FIELD_MAP.items():
                if col_norm == key.lower().replace(" ", "_"):
                    mapping.append({
                        "business_semantic": BUSINESS_SEMANTIC_NAMES.get(sem, sem),
                        "source_column": col,
                        "match_method": "alias_match",
                        "data_type": str(df[col].dtype),
                        "available": True,
                        "notes": ""
                    })
                    matched = True
                    break
            if not matched:
                mapping.append({
                    "business_semantic": "",
                    "source_column": col,
                    "match_method": "not_mapped",
                    "data_type": str(df[col].dtype),
                    "available": False,
                    "notes": "\u672a\u5339\u914d\u5230\u5df2\u77e5\u4e1a\u52a1\u8bed\u4e49"
                })
    return mapping


def _get_mapped_column(df, semantic):
    """Get the actual column name for a business semantic, or None."""
    for col in df.columns:
        col_norm = _normalize_column(col)
        if col_norm in BUSINESS_FIELD_MAP and BUSINESS_FIELD_MAP[col_norm] == semantic:
            return col
    return None


# Boolean parsing

def _parse_boolean_series(series):
    """Parse a boolean-like series into True/False/NaN."""
    result = pd.Series([np.nan] * len(series), index=series.index)
    if series.dtype == bool:
        return series.astype(float)
    if pd.api.types.is_numeric_dtype(series):
        result = series.astype(float)
        result = result.map({1.0: True, 0.0: False, 1: True, 0: False})
        return result
    str_s = series.astype(str).str.strip().str.lower()
    true_vals = {"true", "yes", "y", "\u662f", "1", "1.0"}
    false_vals = {"false", "no", "n", "\u5426", "0", "0.0"}
    result = str_s.map(lambda x: True if x in true_vals else (False if x in false_vals else np.nan))
    return result


# Safe division

def _safe_div(a, b):
    """Safe division returning None for zero denominator."""
    if b is None or (isinstance(b, (int, float)) and b == 0):
        return None
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a / b
    return None


# Date detection (preserved from v1.1.2; v1.9.2 UP-014 pandas 3.x compatibility fix)

class GeneralDateParseError(Exception):
    """Controlled exception for date parsing failures in the shared general/business/
    modeling date-detection path (v1.9.2 UP-014).

    Carries the field name, processing stage, and original error summary so the
    caller can produce an auditable failure record instead of silently degrading
    a real date column to categorical.
    """
    def __init__(self, field_name, stage, original_error):
        self.field_name = field_name
        self.stage = stage  # e.g. "date_keyword_detection" or "string_dtype_detection"
        self.original_error = str(original_error)
        msg = (
            f"日期解析失败: 字段='{field_name}', "
            f"阶段='{stage}', 原始错误={original_error}"
        )
        super().__init__(msg)


def _parse_date_series_general(series, field_name="unknown", stage="unknown"):
    """Shared date parsing helper for the general/business/modeling date path.

    v1.9.2 (UP-014): pandas 3.x compatibility fix. Uses format="mixed" first,
    falling back to format-inference parsing only when format="mixed" itself is
    unsupported (TypeError). The legacy infer_datetime_format=True argument is
    removed entirely and no compatibility branch for it is retained.

    Strict exception boundary:
    - Only TypeError from format="mixed" triggers the fallback.
    - Any other exception raises GeneralDateParseError with field_name, stage,
      and original error — never silently returns empty results.

    Returns (parsed_series, success_count, total_count, error_message).
    error_message is empty on success, or describes the issue on failure.
    """
    total = len(series.dropna())
    if total == 0:
        return pd.Series([pd.NaT] * len(series), index=series.index), 0, 0, "series is empty"

    try:
        parsed = pd.to_datetime(series, errors="coerce", format="mixed")
    except TypeError:
        # format="mixed" not supported in this pandas version — fallback
        try:
            parsed = pd.to_datetime(series, errors="coerce")
        except Exception as e:
            raise GeneralDateParseError(field_name, stage, e)
    except Exception as e:
        # Any other exception is unexpected — raise controlled error
        raise GeneralDateParseError(field_name, stage, e)

    success = int(parsed.notna().sum())
    return parsed, success, total, ""


def _detect_date_column(df):
    """Detect date columns. Preserved from v1.1.2; v1.9.2 (UP-014) fixes the
    pandas 3.x compatibility of the shared date-recognition path.

    The legacy infer_datetime_format=True argument is removed. Parsing uses the
    pandas 3.x-compatible format="mixed" with a TypeError-only fallback. Unknown
    parse exceptions are surfaced as GeneralDateParseError (auditable) instead of
    being silently swallowed, so a real date column is never silently downgraded
    to categorical. The original date-keyword priority and 0.8 coverage threshold
    are preserved.
    """
    date_keywords = ["date", "time", "\u65e5\u671f", "\u65f6\u95f4", "\u4e0b\u5355", "\u8ba2\u5355\u65e5\u671f"]
    for col in df.columns:
        col_lower = col.lower().replace(" ", "_").replace("\u3000", "_")
        if any(kw in col_lower for kw in date_keywords):
            parsed, success, total, _ = _parse_date_series_general(
                df[col], field_name=col, stage="date_keyword_detection"
            )
            if success / max(len(df), 1) >= 0.8:
                return col
    for col in df.columns:
        if df[col].dtype in ("object", "string") or isinstance(df[col].dtype, pd.StringDtype):
            parsed, success, total, _ = _parse_date_series_general(
                df[col], field_name=col, stage="string_dtype_detection"
            )
            if success / max(len(df), 1) >= 0.8:
                return col
    return None


# Column classification (preserved from v1.1.2)

def _is_string_dtype(series):
    """Check if a series has string-like dtype (object, str, or StringDtype)."""
    dtype = series.dtype
    if dtype == object:
        return True
    if isinstance(dtype, pd.StringDtype):
        return True
    try:
        if str(dtype) == "str":
            return True
    except Exception:
        pass
    return False


def _classify_columns(df, date_col):
    """Classify columns into date/numeric/categorical/id_like.
    
    v1.4.1: Handle pandas str dtype by attempting numeric conversion.
    """
    id_keywords = ["id", "key", "code", "uuid", "hash", "token", "\u7f16\u53f7"]
    numeric_fields = []
    categorical_fields = []
    id_like_fields = []
    for col in df.columns:
        if col == date_col:
            continue
        col_lower = col.lower().replace(" ", "_").replace("\u3000", "_")
        if any(kw in col_lower for kw in id_keywords):
            if df[col].nunique() / max(len(df), 1) > 0.5:
                id_like_fields.append(col)
                continue
        if pd.api.types.is_numeric_dtype(df[col]):
            numeric_fields.append(col)
        elif _is_string_dtype(df[col]):
            # v1.4.1: Try numeric conversion for string columns
            # But avoid classifying boolean-like columns as numeric
            unique_vals = df[col].dropna().unique()
            unique_str = set(str(v).strip().lower() for v in unique_vals if pd.notna(v))
            bool_indicators = {"true", "false", "yes", "no", "y", "n", "paid"}
            if unique_str & bool_indicators:
                categorical_fields.append(col)
            else:
                try:
                    numeric_vals = pd.to_numeric(df[col], errors="coerce")
                    if numeric_vals.notna().sum() / max(len(df), 1) >= 0.5:
                        numeric_fields.append(col)
                    else:
                        categorical_fields.append(col)
                except Exception:
                    categorical_fields.append(col)
        else:
            categorical_fields.append(col)
    return numeric_fields, categorical_fields, id_like_fields


# Aggregation semantics (preserved from v1.1.2)

def _detect_aggregation_semantics(df, date_col):
    """Detect if each date has single or multiple records."""
    if date_col is None:
        return "unknown"
    counts = df[date_col].value_counts()
    if counts.max() <= 1:
        return "daily_value"
    return "aggregate"


# v1.2.2 - Discount Semantic Detection & Business Rule

DISCOUNT_AMOUNT_PATTERNS = [
    "折扣金额", "优惠金额", "discount_amount", "discount_value", "coupon_amount"
]

DISCOUNT_RATE_PATTERNS = [
    "折扣率", "折扣比例", "discount_rate", "discount_pct", "discount_percent"
]

DISCOUNT_AMBIGUOUS_PATTERNS = [
    "折扣", "discount"
]


def _detect_discount_columns(df):
    """Detect discount-related columns and classify their semantics."""
    result = {
        "amount_col": None,
        "rate_col": None,
        "ambiguous_col": None,
        "discount_semantic": "none",
        "notes": ""
    }
    amount_col = None
    rate_col = None
    ambiguous_col = None
    for col in df.columns:
        col_norm = _normalize_column(col)
        if any(p == col_norm for p in DISCOUNT_AMOUNT_PATTERNS):
            amount_col = col
            continue
        if any(p == col_norm for p in DISCOUNT_RATE_PATTERNS):
            rate_col = col
            continue
        if col_norm in ("折扣", "discount"):
            ambiguous_col = col
            continue
    result["amount_col"] = amount_col
    result["rate_col"] = rate_col
    result["ambiguous_col"] = ambiguous_col
    has_amount = amount_col is not None
    has_rate = rate_col is not None
    has_ambiguous = ambiguous_col is not None
    if has_amount and has_rate:
        result["discount_semantic"] = "both"
        result["notes"] = "同时存在折扣金额和折扣率字段，需业务确认组合规则"
    elif has_amount:
        result["discount_semantic"] = "amount"
        result["notes"] = "识别到折扣金额字段: " + str(amount_col)
    elif has_rate:
        result["discount_semantic"] = "rate"
        result["notes"] = "识别到折扣率字段: " + str(rate_col)
    elif has_ambiguous:
        result["discount_semantic"] = "ambiguous"
        result["notes"] = "字段'" + str(ambiguous_col) + "'名称无明确金额/比例语义，需业务确认折扣口径"
    else:
        result["discount_semantic"] = "none"
        result["notes"] = "未识别到折扣相关字段"
    return result


def _parse_discount_rate(series):
    """Parse discount rate values from a series."""
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().any():
        min_val = numeric.min()
        max_val = numeric.max()
        if min_val >= 0 and max_val <= 1:
            return numeric
        if min_val >= 0 and max_val <= 100:
            col_name = series.name if hasattr(series, 'name') and series.name else ""
            col_lower = str(col_name).lower()
            rate_indicators = ["rate", "pct", "percent", "比例", "率"]
            if any(ind in col_lower for ind in rate_indicators):
                return numeric / 100.0
    return None


def _detect_base_amount_columns(df):
    """Detect base amount columns for revenue calculation."""
    result = {
        "original_price_col": None,
        "unit_price_col": None,
        "quantity_col": None,
        "base_amount_source": "unavailable",
        "notes": ""
    }
    orig_col = _get_mapped_column(df, "order_original_price")
    if orig_col:
        result["original_price_col"] = orig_col
    price_col = _get_mapped_column(df, "unit_price")
    if price_col:
        result["unit_price_col"] = price_col
    qty_col = _get_mapped_column(df, "quantity")
    if qty_col:
        result["quantity_col"] = qty_col
    if result["original_price_col"]:
        result["base_amount_source"] = "order_original_price"
        result["notes"] = "使用订单原价字段: " + str(result["original_price_col"])
    elif result["unit_price_col"] and result["quantity_col"]:
        result["base_amount_source"] = "quantity_x_unit_price"
        result["notes"] = "使用数量(" + str(result["quantity_col"]) + ") x 单价(" + str(result["unit_price_col"]) + ")"
    else:
        result["base_amount_source"] = "unavailable"
        result["notes"] = "缺少订单原价字段，且无法通过数量x单价计算基准金额"
    return result


def _compute_business_rule(df, discount_info, base_amount_info, revenue_col, tolerance=0.02):
    """Compute business rule consistency check with proper discount semantics."""
    if not revenue_col or not pd.api.types.is_numeric_dtype(df[revenue_col]):
        return {
            "rule_status": "not_applicable",
            "discount_semantic": discount_info["discount_semantic"],
            "base_amount_source": base_amount_info["base_amount_source"],
            "formula": "",
            "matching_rows": 0, "mismatching_rows": 0, "match_rate": None,
            "total_actual_revenue": 0.0, "total_calculated_revenue": 0.0, "total_difference": 0.0,
            "notes": "缺少收入字段，无法执行业务规则检查"
        }
    if base_amount_info["base_amount_source"] == "unavailable":
        return {
            "rule_status": "not_applicable",
            "discount_semantic": discount_info["discount_semantic"],
            "base_amount_source": base_amount_info["base_amount_source"],
            "formula": "",
            "matching_rows": 0, "mismatching_rows": 0, "match_rate": None,
            "total_actual_revenue": float(df[revenue_col].sum()),
            "total_calculated_revenue": 0.0, "total_difference": 0.0,
            "notes": "缺少基准金额字段（订单原价或数量x单价），无法执行业务规则检查"
        }
    if discount_info["discount_semantic"] == "ambiguous":
        return {
            "rule_status": "not_applicable",
            "discount_semantic": "ambiguous",
            "base_amount_source": base_amount_info["base_amount_source"],
            "formula": "",
            "matching_rows": 0, "mismatching_rows": 0, "match_rate": None,
            "total_actual_revenue": float(df[revenue_col].sum()),
            "total_calculated_revenue": 0.0, "total_difference": 0.0,
            "notes": discount_info["notes"] + "，无法自动确定折扣口径，需业务确认"
        }
    if discount_info["discount_semantic"] == "both":
        return {
            "rule_status": "not_applicable",
            "discount_semantic": "both",
            "base_amount_source": base_amount_info["base_amount_source"],
            "formula": "",
            "matching_rows": 0, "mismatching_rows": 0, "match_rate": None,
            "total_actual_revenue": float(df[revenue_col].sum()),
            "total_calculated_revenue": 0.0, "total_difference": 0.0,
            "notes": "同时存在折扣金额和折扣率字段，需业务确认组合规则，无法自动计算"
        }
    if base_amount_info["base_amount_source"] == "order_original_price":
        base_col = base_amount_info["original_price_col"]
        base_amount = pd.to_numeric(df[base_col], errors="coerce")
        formula_base = str(base_col)
    else:
        qty_col = base_amount_info["quantity_col"]
        price_col = base_amount_info["unit_price_col"]
        qty = pd.to_numeric(df[qty_col], errors="coerce")
        price = pd.to_numeric(df[price_col], errors="coerce")
        base_amount = qty * price
        formula_base = str(qty_col) + " x " + str(price_col)
    revenue = pd.to_numeric(df[revenue_col], errors="coerce")
    if discount_info["discount_semantic"] == "amount":
        disc_col = discount_info["amount_col"]
        discount_val = pd.to_numeric(df[disc_col], errors="coerce")
        calculated = base_amount - discount_val
        formula = formula_base + " - " + str(disc_col)
    elif discount_info["discount_semantic"] == "rate":
        disc_col = discount_info["rate_col"]
        raw_rate = df[disc_col]
        parsed_rate = _parse_discount_rate(raw_rate)
        if parsed_rate is None:
            return {
                "rule_status": "not_applicable",
                "discount_semantic": "rate",
                "base_amount_source": base_amount_info["base_amount_source"],
                "formula": "",
                "matching_rows": 0, "mismatching_rows": 0, "match_rate": None,
                "total_actual_revenue": float(revenue.sum()),
                "total_calculated_revenue": 0.0, "total_difference": 0.0,
                "notes": "折扣率字段(" + str(disc_col) + ")的值无法可靠解析为比例"
            }
        calculated = base_amount * (1 - parsed_rate)
        formula = formula_base + " x (1 - " + str(disc_col) + ")"
    else:
        calculated = base_amount
        formula = formula_base
    valid_mask = revenue.notna() & calculated.notna()
    if valid_mask.sum() == 0:
        return {
            "rule_status": "not_applicable",
            "discount_semantic": discount_info["discount_semantic"],
            "base_amount_source": base_amount_info["base_amount_source"],
            "formula": formula,
            "matching_rows": 0, "mismatching_rows": 0, "match_rate": None,
            "total_actual_revenue": 0.0, "total_calculated_revenue": 0.0, "total_difference": 0.0,
            "notes": "无有效数据行用于业务规则检查"
        }
    rev_valid = revenue[valid_mask]
    calc_valid = calculated[valid_mask]
    diff = rev_valid - calc_valid
    threshold = rev_valid.abs() * tolerance
    matching = (diff.abs() <= threshold).sum()
    mismatching = (diff.abs() > threshold).sum()
    total_rows = matching + mismatching
    match_rate = matching / total_rows if total_rows > 0 else None
    return {
        "rule_status": "computed",
        "discount_semantic": discount_info["discount_semantic"],
        "base_amount_source": base_amount_info["base_amount_source"],
        "formula": formula,
        "matching_rows": int(matching),
        "mismatching_rows": int(mismatching),
        "match_rate": round(match_rate, 6) if match_rate is not None else None,
        "total_actual_revenue": float(rev_valid.sum()),
        "total_calculated_revenue": float(calc_valid.sum()),
        "total_difference": float(rev_valid.sum() - calc_valid.sum()),
        "notes": ""
    }


# v1.1.2 report writers (preserved, updated for v1.2.2)

def _write_analysis_report(df, date_col, numeric_fields, categorical_fields,
                           id_like_fields, date_range, agg_semantics,
                           business_rule_result, charts_info, output_dir,
                           source_file, discount_info=None, base_amount_info=None,
                           raw_missing_total=None, raw_missing_by_column=None,
                           nonempty_parse_failures=None, anomaly_info=None,
                           nonempty_parse_failure_examples=None,
                           time_series_info=None):
    """Write analysis_report.md. Updated for v1.2.6 parse failure details."""
    if raw_missing_total is None:
        raw_missing_total = int(df.isnull().sum().sum())
    if raw_missing_by_column is None:
        raw_missing_by_column = {col: int(df[col].isna().sum()) for col in df.columns if df[col].isna().sum() > 0}
    if nonempty_parse_failures is None:
        nonempty_parse_failures = {}
    if nonempty_parse_failure_examples is None:
        nonempty_parse_failure_examples = []
    lines = []
    lines.append("# CSV 数据分析报告\n")
    lines.append("**源文件**: " + source_file + "\n")
    lines.append("**分析时间**: " + datetime.now().strftime('%Y-%m-%d %H:%M:%S') + "\n")
    lines.append("**版本**: v" + SKILL_VERSION + " (" + UPGRADE_ID + ")\n")
    lines.append("## 1. 数据集概览\n")
    lines.append("- 行数: " + format(len(df), ','))
    lines.append("- 列数: " + str(len(df.columns)))
    lines.append("- 列名: " + ', '.join(df.columns))
    lines.append("")
    lines.append("## 2. 字段类型\n")
    if date_col:
        lines.append("- 日期字段: " + str(date_col))
    lines.append("- 数值字段 (" + str(len(numeric_fields)) + "): " + ', '.join(numeric_fields))
    lines.append("- 分类字段 (" + str(len(categorical_fields)) + "): " + ', '.join(categorical_fields))
    if id_like_fields:
        lines.append("- ID类字段 (" + str(len(id_like_fields)) + "): " + ', '.join(id_like_fields))
    lines.append("")
    lines.append("## 3. 数据质量\n")
    lines.append("- 原始空值总数: " + str(raw_missing_total))
    lines.append("- 非空解析失败数: " + str(sum(nonempty_parse_failures.values())))
    lines.append("- 重复行数: " + str(int(df.duplicated().sum())))
    if anomaly_info:
        lines.append("- 异常候选数: " + str(anomaly_info.get("anomaly_candidate_count", 0)))
    if date_col:
        lines.append("- 日期范围: " + str(date_range['min']) + " ~ " + str(date_range['max']))
    lines.append("- 聚合语义: " + agg_semantics)
    lines.append("")
    lines.append("## 4. 数值分析\n")
    if numeric_fields:
        desc = df[numeric_fields].describe().to_string()
        lines.append("```")
        lines.append(desc)
        lines.append("```\n")
        # v1.2.6: document effective sample sizes with raw missing AND parse failures
        lines.append("**有效样本说明**:\n")
        for col in numeric_fields:
            raw_miss = raw_missing_by_column.get(col, 0)
            parse_fail = nonempty_parse_failures.get(col, 0)
            eff = _compute_effective_sample_size(len(df), raw_miss, parse_fail)
            parts = [f"有效样本 {eff}"]
            if raw_miss > 0:
                parts.append(f"原始空值 {raw_miss}")
            if parse_fail > 0:
                parts.append(f"解析失败 {parse_fail}")
            lines.append("- " + col + ": " + "、".join(parts))
        lines.append("")
        if len(numeric_fields) >= 2:
            corr = df[numeric_fields].corr()
            lines.append("**相关性矩阵**:\n")
            lines.append("```")
            lines.append(corr.to_string())
            lines.append("```\n")
    else:
        lines.append("无数值字段。\n")
    lines.append("## 5. 分类分析\n")
    for col in categorical_fields:
        if col == date_col:
            continue
        vc = df[col].value_counts().head(10)
        lines.append("**" + str(col) + "** (Top 10):")
        for val, cnt in vc.items():
            pct = cnt / len(df) * 100
            lines.append("  - " + str(val) + ": " + str(cnt) + " (" + format(pct, '.1f') + "%)")
        lines.append("")
    lines.append("## 6. 时间序列\n")
    if date_col:
        lines.append("- 日期字段: " + str(date_col))
        lines.append("- 时间跨度: " + str(date_range['min']) + " ~ " + str(date_range['max']))
        lines.append("- 数据记录聚合语义: " + agg_semantics)
        if time_series_info is not None:
            ts_status = str(time_series_info.get("status", "unknown"))
            lines.append("- 时间序列状态: " + ts_status)
            if ts_status == "completed":
                lines.append("- 趋势指标: " + str(time_series_info.get("metric_field", "")))
                aggregation = time_series_info.get("aggregation")
                aggregation_label = {
                    "daily_sum": "按日求和",
                    "daily_mean": "按日平均值",
                }.get(aggregation, str(aggregation or ""))
                lines.append("- 趋势指标聚合方式: " + aggregation_label)
                lines.append("- 时间序列图: " + str(time_series_info.get("chart_file", "")))
            elif time_series_info.get("reason"):
                lines.append("- 未生成图表原因: " + str(time_series_info["reason"]))
    else:
        lines.append("未检测到日期字段。\n")
    lines.append("## 7. 图表\n")
    for chart_type, path in charts_info:
        if path:
            lines.append("- " + chart_type + ": " + os.path.basename(path))
    lines.append("")
    lines.append("## 8. 业务规则候选一致性检查\n")
    if business_rule_result:
        br = business_rule_result
        if br.get("rule_status") == "computed":
            lines.append("- 规则状态: " + str(br['rule_status']))
            lines.append("- 折扣语义: " + str(br.get('discount_semantic', 'N/A')))
            lines.append("- 基准金额来源: " + str(br.get('base_amount_source', 'N/A')))
            lines.append("- 公式: " + str(br.get('formula', 'N/A')))
            lines.append("- 匹配行: " + str(br['matching_rows']))
            lines.append("- 不匹配行: " + str(br['mismatching_rows']))
            if br.get('match_rate') is not None:
                lines.append("- 匹配率: " + format(br['match_rate'] * 100, '.2f') + "%")
            lines.append("- 实际收入总额: " + format(br['total_actual_revenue'], '.2f'))
            lines.append("- 计算收入总额: " + format(br['total_calculated_revenue'], '.2f'))
            lines.append("- 差异: " + format(br['total_difference'], '.2f'))
            lines.append("")
            lines.append("*注：本检查为候选一致性检查，不匹配结果可能源于字段语义差异或业务口径不同，不代表数据错误。*")
        else:
            lines.append("- 规则状态: " + str(br.get('rule_status', 'not_applicable')))
            if br.get('notes'):
                lines.append("- 说明: " + str(br['notes']))
    else:
        lines.append("未执行（缺少必要字段）。\n")
    lines.append("## 9. 结论\n")
    lines.append("### 确定性结论\n")
    lines.append("- 数据集包含 " + format(len(df), ',') + " 行、" + str(len(df.columns)) + " 列。")
    if numeric_fields:
        lines.append("- 包含 " + str(len(numeric_fields)) + " 个数值字段。")
    if categorical_fields:
        lines.append("- 包含 " + str(len(categorical_fields)) + " 个分类字段。")
    if date_col:
        lines.append("- 时间跨度: " + str(date_range['min']) + " ~ " + str(date_range['max']) + "。")
    lines.append("")
    lines.append("### 候选结论\n")
    if business_rule_result and business_rule_result.get("rule_status") == "computed":
        br = business_rule_result
        mr = br['match_rate']
        if mr is not None:
            lines.append("- 业务规则候选一致性: " + format(mr * 100, '.2f') + "% 的行满足 " + str(br.get('formula', '公式')) + "。")
            lines.append("  - 折扣语义: " + str(br.get('discount_semantic', 'N/A')))
            lines.append("  - 基准金额来源: " + str(br.get('base_amount_source', 'N/A')))
            lines.append("  - 此结果为候选口径，不匹配可能源于字段语义差异或业务口径不同。")
    elif business_rule_result:
        lines.append("- 业务规则候选一致性检查未执行: " + str(business_rule_result.get('notes', '缺少必要字段')))
    lines.append("")
    lines.append("### 需业务确认项\n")
    lines.append("- 数据口径（是否含税、是否含运费等）。")
    lines.append("- 异常值的业务含义。")
    lines.append("- 字段的业务定义是否与当前分析假设一致。")
    lines.append("")
    report = "\n".join(lines)
    if output_dir:
        path = os.path.join(output_dir, "analysis_report.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(report)
        return path
    return report


def _write_data_quality_report(df, date_col, numeric_fields, categorical_fields,
                               id_like_fields, output_dir, raw_missing_total=None,
                               raw_missing_by_column=None, nonempty_parse_failures=None,
                               anomaly_info=None, nonempty_parse_failure_examples=None):
    """Write data_quality_report.md. Updated for v1.2.6 parse failure details."""
    if raw_missing_total is None:
        raw_missing_total = int(df.isnull().sum().sum())
    if raw_missing_by_column is None:
        raw_missing_by_column = {col: int(df[col].isna().sum()) for col in df.columns if df[col].isna().sum() > 0}
    if nonempty_parse_failures is None:
        nonempty_parse_failures = {}
    if nonempty_parse_failure_examples is None:
        nonempty_parse_failure_examples = []
    lines = []
    lines.append("# 数据质量报告\n")
    lines.append("**分析时间**: " + datetime.now().strftime('%Y-%m-%d %H:%M:%S') + "\n")
    lines.append("## 摘要\n")
    lines.append("- 总行数: " + format(len(df), ','))
    lines.append("- 总列数: " + str(len(df.columns)))
    lines.append("- 原始空值总数: " + format(raw_missing_total, ','))
    lines.append("- 非空解析失败数: " + format(sum(nonempty_parse_failures.values()), ','))
    lines.append("- 重复行数: " + format(int(df.duplicated().sum()), ','))
    if anomaly_info:
        lines.append("- 异常候选数: " + str(anomaly_info.get("anomaly_candidate_count", 0)))
    lines.append("")
    lines.append("## 列详情\n")
    lines.append("| 列名 | 类型 | 非空数 | 原始空值 | 原始空值率 | 非空解析失败 | 有效样本 | 唯一值 | 示例值 |")
    lines.append("|------|------|--------|----------|------------|--------------|----------|--------|--------|")
    for col in df.columns:
        col_type = "date" if col == date_col else \
                   "numeric" if col in numeric_fields else \
                   "id_like" if col in id_like_fields else "categorical"
        non_null = int(df[col].notna().sum())
        raw_miss = raw_missing_by_column.get(col, 0)
        raw_miss_rate = raw_miss / max(len(df), 1) * 100
        parse_fail = nonempty_parse_failures.get(col, 0)
        eff = _compute_effective_sample_size(len(df), raw_miss, parse_fail)
        nunique = df[col].nunique()
        sample_vals = ", ".join(str(v) for v in df[col].dropna().unique()[:3])
        lines.append("| " + str(col) + " | " + col_type + " | " + format(non_null, ',') +
                     " | " + str(raw_miss) + " | " + format(raw_miss_rate, '.1f') + "%" +
                     " | " + str(parse_fail) + " | " + str(eff) +
                     " | " + format(nunique, ',') + " | " + sample_vals + " |")
    lines.append("")
    lines.append("## 发现的问题\n")
    missing_cols = [col for col, cnt in raw_missing_by_column.items() if cnt > 0]
    if missing_cols:
        lines.append("### 原始空值\n")
        for col in missing_cols:
            n_miss = raw_missing_by_column[col]
            lines.append("- **" + str(col) + "**: " + str(n_miss) + " 个原始空值 (" + format(n_miss/len(df)*100, '.1f') + "%)")
    else:
        lines.append("- 未发现原始空值。\n")
    parse_fail_cols = [col for col, cnt in nonempty_parse_failures.items() if cnt > 0]
    if parse_fail_cols:
        lines.append("### 非空解析失败\n")
        for col in parse_fail_cols:
            n_fail = nonempty_parse_failures[col]
            lines.append("- **" + str(col) + "**: " + str(n_fail) + " 个非空值无法解析为预期类型")
        lines.append("")
        lines.append("**解析失败示例**:\n")
        for ex in nonempty_parse_failure_examples[:10]:
            lines.append("- 第 " + str(ex["row"]) + " 行: 字段 '" + ex["field"] + "', 原始文本 '" +
                         ex["raw_text"] + "', 期望类型 " + ex["expected_type"] + ", 原因: " + ex["reason"])
        if len(nonempty_parse_failure_examples) > 10:
            lines.append("\n*注：仅展示前 10 条示例，完整列表见 summary.json.data_quality.nonempty_parse_failure_examples。*\n")
    dup_count = int(df.duplicated().sum())
    if dup_count > 0:
        lines.append("- 发现 " + str(dup_count) + " 行重复数据。\n")
    if anomaly_info and anomaly_info.get("anomaly_candidates"):
        lines.append("### 异常候选\n")
        lines.append("检测方法:\n")
        for method in anomaly_info.get("anomaly_detection_methods", []):
            lines.append("- " + method)
        lines.append("")
        lines.append("| 行号 | 字段 | 值 | 触发规则 | 级别 | 交叉证据 | 可能影响 |")
        lines.append("|------|------|-----|----------|------|----------|----------|")
        for c in anomaly_info["anomaly_candidates"][:20]:
            level_str = "⚠ 已标记" if c["level"] == "flagged" else "候选"
            lines.append("| " + str(c["row"]) + " | " + c["field"] + " | " + str(c["value"]) +
                         " | " + c["rule"] + " | " + level_str +
                         " | " + (c.get("evidence", "") or "-") +
                         " | " + (c.get("potential_impact", "") or "-") + " |")
        if len(anomaly_info["anomaly_candidates"]) > 20:
            lines.append("\n*注：仅展示前 20 条异常候选，完整列表见 summary.json.data_quality.anomaly_candidates。*\n")
        lines.append("")
        lines.append("*注：异常候选默认仍计入原始 KPI，未经用户或业务规则确认不得自动剔除或改写。*\n")
    lines.append("## 建议\n")
    lines.append("- 保留原始数据；填充、剔除或调整必须先确认业务口径并获得用户明确授权。")
    lines.append("- 对非空解析失败的值，建议检查源数据格式。")
    lines.append("- 对重复行，建议确认是否为业务允许的重复。")
    lines.append("- 异常候选需业务确认后再决定是否调整。")
    lines.append("")
    report = "\n".join(lines)
    if output_dir:
        path = os.path.join(output_dir, "data_quality_report.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(report)
        return path
    return report


def _write_summary_json(df, date_col, numeric_fields, categorical_fields,
                        id_like_fields, date_range, business_rule_result,
                        charts, output_files, output_dir, source_file,
                        raw_missing_total=None, raw_missing_by_column=None,
                        nonempty_parse_failures=None, anomaly_info=None,
                        nonempty_parse_failure_examples=None,
                        time_series_info=None):
    """Write summary.json. Updated for v1.2.6 parse failure details."""
    summary = OrderedDict()
    summary["skill_name"] = "csv-data-analyst"
    summary["skill_version"] = SKILL_VERSION
    summary["source_file"] = source_file
    summary["rows"] = len(df)
    summary["columns"] = len(df.columns)
    summary["column_names"] = list(df.columns)
    summary["date_fields"] = [date_col] if date_col else []
    summary["numeric_fields"] = numeric_fields
    summary["categorical_fields"] = categorical_fields
    summary["id_like_fields"] = id_like_fields
    # v1.2.6: missing_values must match raw_missing_total
    summary["missing_values"] = raw_missing_total if raw_missing_total is not None else int(df.isnull().sum().sum())
    summary["duplicate_rows"] = int(df.duplicated().sum())
    if date_col:
        summary["date_range"] = {"min": str(date_range["min"]), "max": str(date_range["max"])}
    if business_rule_result:
        summary["business_rule_status"] = business_rule_result.get("rule_status", "not_applicable")
        summary["business_rule"] = business_rule_result
    else:
        summary["business_rule_status"] = "not_applicable"
    # v1.2.6: structured data_quality object with parse failure examples
    dq = OrderedDict()
    dq["raw_missing_total"] = raw_missing_total if raw_missing_total is not None else int(df.isnull().sum().sum())
    dq["raw_missing_by_column"] = raw_missing_by_column if raw_missing_by_column else {}
    dq["nonempty_parse_failures"] = nonempty_parse_failures if nonempty_parse_failures else {}
    dq["nonempty_parse_failure_examples"] = nonempty_parse_failure_examples if nonempty_parse_failure_examples else []
    dq["duplicate_rows"] = int(df.duplicated().sum())
    if anomaly_info:
        dq["anomaly_candidate_count"] = anomaly_info.get("anomaly_candidate_count", 0)
        dq["anomaly_detection_methods"] = anomaly_info.get("anomaly_detection_methods", [])
        dq["anomaly_candidate_examples"] = anomaly_info.get("anomaly_candidates", [])
    else:
        dq["anomaly_candidate_count"] = 0
        dq["anomaly_detection_methods"] = []
        dq["anomaly_candidate_examples"] = []
    summary["data_quality"] = dq
    if time_series_info is not None:
        summary["time_series_info"] = time_series_info
    summary["charts"] = [os.path.basename(c[1]) for c in charts if c[1]]
    summary["output_files"] = [p for p in output_files if p]
    if output_dir:
        path = os.path.join(output_dir, "summary.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        return path
    return summary


def _write_column_profile(df, output_dir, raw_missing_by_column=None,
                          nonempty_parse_failures=None):
    """Write column_profile.csv. Updated for v1.2.6 parse failure details."""
    if raw_missing_by_column is None:
        raw_missing_by_column = {}
    if nonempty_parse_failures is None:
        nonempty_parse_failures = {}
    rows = []
    for col in df.columns:
        raw_miss = raw_missing_by_column.get(col, 0)
        parse_fail = nonempty_parse_failures.get(col, 0)
        eff = _compute_effective_sample_size(len(df), raw_miss, parse_fail)
        rows.append({
            "column": col,
            "dtype": str(df[col].dtype),
            "count": len(df),
            "non_null": int(df[col].notna().sum()),
            "null_count": int(df[col].isna().sum()),
            "null_pct": round(df[col].isna().sum() / len(df) * 100, 2),
            "raw_missing": raw_miss,
            "parse_failures": parse_fail,
            "effective_sample": eff,
            "unique": df[col].nunique(),
            "unique_pct": round(df[col].nunique() / len(df) * 100, 2),
        })
    profile_df = pd.DataFrame(rows)
    if output_dir:
        path = os.path.join(output_dir, "column_profile.csv")
        profile_df.to_csv(path, index=False, encoding="utf-8-sig")
        return path
    return profile_df


def _write_business_rule_check(df, discount_info, base_amount_info, revenue_col, output_dir,
                                business_rule_result=None):
    """Write business_rule_check.csv with summary/detail structure.

    Always generates the CSV file when output_dir is set, regardless of
    whether the rule is computable. Uses the shared business_rule_result
    for summary metadata to ensure consistency across all outputs.

    CSV header fields:
      record_type,record_index,base_amount,discount_value,actual_revenue,
      calculated_revenue,difference,match,rule_status,discount_semantic,
      base_amount_source,formula,matching_rows,mismatching_rows,match_rate,
      total_actual_revenue,total_calculated_revenue,total_difference,notes
    """
    if not output_dir:
        return None
    path = os.path.join(output_dir, "business_rule_check.csv")
    br = business_rule_result or {}
    rule_status = br.get("rule_status", "not_applicable")
    discount_semantic = br.get("discount_semantic", discount_info.get("discount_semantic", "none"))
    base_amount_source = br.get("base_amount_source", base_amount_info.get("base_amount_source", "unavailable"))
    formula = br.get("formula", "")
    notes = br.get("notes", "")

    rows = []

    # Build summary row
    summary_row = {
        "record_type": "summary",
        "record_index": "",
        "base_amount": "",
        "discount_value": "",
        "actual_revenue": "",
        "calculated_revenue": "",
        "difference": "",
        "match": "",
        "rule_status": rule_status,
        "discount_semantic": discount_semantic,
        "base_amount_source": base_amount_source,
        "formula": formula,
        "matching_rows": br.get("matching_rows", ""),
        "mismatching_rows": br.get("mismatching_rows", ""),
        "match_rate": br.get("match_rate", ""),
        "total_actual_revenue": br.get("total_actual_revenue", ""),
        "total_calculated_revenue": br.get("total_calculated_revenue", ""),
        "total_difference": br.get("total_difference", ""),
        "notes": notes,
    }
    rows.append(summary_row)

    # Build detail rows only when rule is computed
    if rule_status == "computed":
        if base_amount_info["base_amount_source"] == "order_original_price":
            base_col = base_amount_info["original_price_col"]
            base_amount = pd.to_numeric(df[base_col], errors="coerce")
        else:
            qty_col = base_amount_info["quantity_col"]
            price_col = base_amount_info["unit_price_col"]
            qty = pd.to_numeric(df[qty_col], errors="coerce")
            price = pd.to_numeric(df[price_col], errors="coerce")
            base_amount = qty * price
        revenue = pd.to_numeric(df[revenue_col], errors="coerce")
        if discount_info["discount_semantic"] == "amount":
            disc_col = discount_info["amount_col"]
            discount_val = pd.to_numeric(df[disc_col], errors="coerce")
            calculated = base_amount - discount_val
        elif discount_info["discount_semantic"] == "rate":
            disc_col = discount_info["rate_col"]
            raw_rate = df[disc_col]
            parsed_rate = _parse_discount_rate(raw_rate)
            if parsed_rate is None:
                discount_val = pd.Series(0, index=df.index)
                calculated = base_amount
            else:
                discount_val = parsed_rate * base_amount
                calculated = base_amount * (1 - parsed_rate)
        else:
            discount_val = pd.Series(0, index=df.index)
            calculated = base_amount
        diff = revenue - calculated
        threshold = revenue.abs() * 0.02
        match = diff.abs() <= threshold
        for i in range(len(df)):
            detail_row = {
                "record_type": "detail",
                "record_index": i + 1,
                "base_amount": base_amount.iloc[i] if pd.notna(base_amount.iloc[i]) else "",
                "discount_value": discount_val.iloc[i] if pd.notna(discount_val.iloc[i]) else "",
                "actual_revenue": revenue.iloc[i] if pd.notna(revenue.iloc[i]) else "",
                "calculated_revenue": calculated.iloc[i] if pd.notna(calculated.iloc[i]) else "",
                "difference": diff.iloc[i] if pd.notna(diff.iloc[i]) else "",
                "match": match.iloc[i] if pd.notna(match.iloc[i]) else "",
                "rule_status": "",
                "discount_semantic": "",
                "base_amount_source": "",
                "formula": "",
                "matching_rows": "",
                "mismatching_rows": "",
                "match_rate": "",
                "total_actual_revenue": "",
                "total_calculated_revenue": "",
                "total_difference": "",
                "notes": "",
            }
            rows.append(detail_row)

    result_df = pd.DataFrame(rows)
    result_df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


# Business Analyst Mode - v1.2.0 (UP-004) preserved, updated for v1.2.2

def _compute_business_kpis(df, field_map, date_col, marketing_grain=None):
    """Compute all business KPIs from mapped fields.

    Args:
      df: DataFrame with parsed data.
      field_map: dict of semantic -> source column name.
      date_col: date column name (or None).
      marketing_grain: optional marketing data grain (session_event, campaign_aggregate, etc.).
                       When session_event with session_id but no order_id, orders metric
                       is set to not_applicable and paid_session_count is added as a derived metric.
    """
    kpis = {}
    def col(sem):
        return field_map.get(sem)
    order_col = col("order_id")
    session_col = col("session_id")
    pm_col = col("payment_success")
    oa_col = col("order_amount")

    # v1.3.1: For marketing session_event data with session_id but no order_id,
    # orders must be not_applicable (session rows are NOT orders)
    if marketing_grain == "session_event" and session_col and not order_col:
        kpis["orders"] = {"value": None, "status": "not_applicable",
                          "method": "", "notes": "会话级数据，无订单标识字段；会话行数不能等同于订单数"}
        # Add derived paid_session_count
        if pm_col:
            pm_parsed, _ = _parse_payment_status(df[pm_col], field_type="payment")
            paid_sessions = int(df.loc[pm_parsed == True, session_col].nunique())
            kpis["paid_session_count"] = {"value": paid_sessions, "status": "derived",
                                          "method": "支付成功会话去重数", "notes": "派生指标：支付成功会话数（非订单数）"}
        else:
            kpis["paid_session_count"] = {"value": None, "status": "not_applicable",
                                          "method": "", "notes": "无支付成功字段"}
    elif order_col:
        kpis["orders"] = {"value": int(df[order_col].nunique()), "status": "computed",
                          "method": "去重订单标识", "notes": ""}
    else:
        kpis["orders"] = {"value": len(df), "status": "degraded",
                          "method": "行数（无订单标识字段）", "notes": "无订单标识字段，使用行数作为订单量"}
    cust_col = col("customer_id")
    if cust_col:
        kpis["customers"] = {"value": int(df[cust_col].nunique()), "status": "computed",
                             "method": "去重客户标识", "notes": ""}
    else:
        kpis["customers"] = {"value": None, "status": "not_applicable",
                             "method": "", "notes": "无客户标识字段"}
    qty_col = col("quantity")
    if qty_col and pd.api.types.is_numeric_dtype(df[qty_col]):
        kpis["quantity"] = {"value": float(df[qty_col].sum()), "status": "computed",
                            "method": "数量字段求和", "notes": ""}
    else:
        kpis["quantity"] = {"value": None, "status": "not_applicable",
                            "method": "", "notes": "无数量字段"}
    rev_col = col("revenue")
    # v1.3.1: For marketing session_event data with payment_success and order_amount,
    # revenue must use "支付成功会话订单金额"口径
    if marketing_grain == "session_event" and pm_col and oa_col:
        pm_parsed, _ = _parse_payment_status(df[pm_col], field_type="payment")
        paid_mask = pm_parsed == True
        paid_revenue = float(pd.to_numeric(df.loc[paid_mask, oa_col], errors="coerce").sum())
        kpis["revenue"] = {"value": paid_revenue, "status": "derived",
                           "method": "支付成功会话订单金额求和", "notes": "派生口径：仅累计支付成功会话的订单金额"}
    elif rev_col and pd.api.types.is_numeric_dtype(df[rev_col]):
        kpis["revenue"] = {"value": float(df[rev_col].sum()), "status": "computed",
                           "method": "收入字段求和", "notes": ""}
    else:
        kpis["revenue"] = {"value": None, "status": "not_applicable",
                           "method": "", "notes": "无收入字段"}
    cost_col = col("total_cost")
    if cost_col and pd.api.types.is_numeric_dtype(df[cost_col]):
        kpis["total_cost"] = {"value": float(df[cost_col].sum()), "status": "computed",
                              "method": "成本字段求和", "notes": ""}
    else:
        kpis["total_cost"] = {"value": None, "status": "not_applicable",
                              "method": "", "notes": "无成本字段"}
    gp_col = col("gross_profit")
    if gp_col and pd.api.types.is_numeric_dtype(df[gp_col]):
        kpis["gross_profit"] = {"value": float(df[gp_col].sum()), "status": "computed",
                                "method": "毛利润字段求和", "notes": ""}
    elif kpis["revenue"]["status"] == "computed" and kpis["total_cost"]["status"] == "computed":
        gp_val = kpis["revenue"]["value"] - kpis["total_cost"]["value"]
        kpis["gross_profit"] = {"value": gp_val, "status": "derived",
                                "method": "收入 - 总成本", "notes": "由收入与总成本推导"}
    else:
        kpis["gross_profit"] = {"value": None, "status": "not_applicable",
                                "method": "", "notes": "无毛利润字段且无法推导"}
    if kpis["gross_profit"]["status"] in ("computed", "derived") and kpis["revenue"]["status"] == "computed":
        gp = kpis["gross_profit"]["value"]
        rv = kpis["revenue"]["value"]
        gm = _safe_div(gp, rv)
        kpis["gross_margin"] = {"value": gm, "status": "computed",
                                "method": "毛利润总额 / 净收入总额", "notes": "总额比"}
    else:
        kpis["gross_margin"] = {"value": None, "status": "not_applicable",
                                "method": "", "notes": "毛利润或收入不可用"}
    if kpis["revenue"]["status"] == "computed" and kpis["orders"]["status"] in ("computed", "degraded"):
        aov = _safe_div(kpis["revenue"]["value"], kpis["orders"]["value"])
        kpis["avg_order_value"] = {"value": aov, "status": "computed",
                                   "method": "净收入总额 / 订单量", "notes": ""}
    else:
        kpis["avg_order_value"] = {"value": None, "status": "not_applicable",
                                   "method": "", "notes": "收入或订单量不可用"}
    mkt_col = col("marketing_cost")
    if mkt_col and pd.api.types.is_numeric_dtype(df[mkt_col]):
        kpis["marketing_cost"] = {"value": float(df[mkt_col].sum()), "status": "computed",
                                  "method": "营销费用字段求和", "notes": ""}
    else:
        kpis["marketing_cost"] = {"value": None, "status": "not_applicable",
                                  "method": "", "notes": "无营销费用字段"}
    ret_col = col("returned")
    if ret_col:
        try:
            ret_parsed = _parse_boolean_series(df[ret_col])
            ret_count = int(ret_parsed.dropna().sum())
            ret_valid = int(ret_parsed.notna().sum())
            if ret_valid > 0:
                ret_rate = _safe_div(ret_count, kpis["orders"]["value"])
                kpis["return_rate"] = {"value": ret_rate, "status": "computed",
                                       "method": "退货记录数 / 订单量",
                                       "notes": "退货记录数: " + str(ret_count)}
            else:
                kpis["return_rate"] = {"value": None, "status": "not_applicable",
                                       "method": "", "notes": "退货字段无法解析"}
        except Exception:
            kpis["return_rate"] = {"value": None, "status": "not_applicable",
                                   "method": "", "notes": "退货字段解析失败"}
    else:
        kpis["return_rate"] = {"value": None, "status": "not_applicable",
                               "method": "", "notes": "无退货字段"}
    if (kpis["gross_profit"]["status"] in ("computed", "derived") and
            kpis["marketing_cost"]["status"] == "computed"):
        gp = kpis["gross_profit"]["value"]
        mc = kpis["marketing_cost"]["value"]
        if mc and mc > 0:
            roi = _safe_div(gp - mc, mc)
            kpis["marketing_roi_candidate"] = {"value": roi, "status": "computed",
                                               "method": "(毛利润总额 - 营销费用总额) / 营销费用总额",
                                               "notes": "候选口径，需业务确认"}
        else:
            kpis["marketing_roi_candidate"] = {"value": None, "status": "not_applicable",
                                               "method": "", "notes": "营销费用总额为零"}
    else:
        kpis["marketing_roi_candidate"] = {"value": None, "status": "not_applicable",
                                           "method": "", "notes": "毛利润或营销费用不可用"}
    rep_col = col("repeat_30d")
    if rep_col:
        try:
            rep_parsed = _parse_boolean_series(df[rep_col])
            rep_true = int(rep_parsed.dropna().sum())
            rep_valid = int(rep_parsed.notna().sum())
            if rep_valid > 0:
                kpis["repeat_label_ratio"] = {"value": _safe_div(rep_true, rep_valid),
                                              "status": "computed",
                                              "method": "复购标签为真记录数 / 有效标签记录数",
                                              "notes": "标签占比，非已验证的真实复购率"}
            else:
                kpis["repeat_label_ratio"] = {"value": None, "status": "not_applicable",
                                              "method": "", "notes": "复购标签无有效记录"}
        except Exception:
            kpis["repeat_label_ratio"] = {"value": None, "status": "not_applicable",
                                          "method": "", "notes": "复购标签解析失败"}
    else:
        kpis["repeat_label_ratio"] = {"value": None, "status": "not_applicable",
                                      "method": "", "notes": "无复购标签字段"}
    ch_col = col("churn_30d")
    if ch_col:
        try:
            ch_parsed = _parse_boolean_series(df[ch_col])
            ch_true = int(ch_parsed.dropna().sum())
            ch_valid = int(ch_parsed.notna().sum())
            if ch_valid > 0:
                kpis["churn_label_ratio"] = {"value": _safe_div(ch_true, ch_valid),
                                             "status": "computed",
                                             "method": "流失标签为真记录数 / 有效标签记录数",
                                             "notes": "标签占比，非已验证的真实流失率"}
            else:
                kpis["churn_label_ratio"] = {"value": None, "status": "not_applicable",
                                             "method": "", "notes": "流失标签无有效记录"}
        except Exception:
            kpis["churn_label_ratio"] = {"value": None, "status": "not_applicable",
                                         "method": "", "notes": "流失标签解析失败"}
    else:
        kpis["churn_label_ratio"] = {"value": None, "status": "not_applicable",
                                     "method": "", "notes": "无流失标签字段"}
    return kpis


def _compute_monthly_metrics(df, field_map, date_col, kpis):
    """Compute monthly business metrics."""
    if not date_col:
        return None
    df_period = df.copy()
    df_period["_period"] = df_period[date_col].dt.to_period("M").astype(str)
    order_col = field_map.get("order_id")
    cust_col = field_map.get("customer_id")
    qty_col = field_map.get("quantity")
    rev_col = field_map.get("revenue")
    cost_col = field_map.get("total_cost")
    gp_col = field_map.get("gross_profit")
    rows = []
    for period, group in sorted(df_period.groupby("_period")):
        n = len(group)
        if order_col:
            orders = int(group[order_col].nunique())
        else:
            orders = n
        if cust_col:
            customers = int(group[cust_col].nunique())
        else:
            customers = None
        if qty_col and pd.api.types.is_numeric_dtype(df[qty_col]):
            quantity = float(group[qty_col].sum())
        else:
            quantity = None
        if rev_col and pd.api.types.is_numeric_dtype(df[rev_col]):
            revenue = float(group[rev_col].sum())
        else:
            revenue = None
        if cost_col and pd.api.types.is_numeric_dtype(df[cost_col]):
            cost = float(group[cost_col].sum())
        else:
            cost = None
        if gp_col and pd.api.types.is_numeric_dtype(df[gp_col]):
            gp = float(group[gp_col].sum())
        elif revenue is not None and cost is not None:
            gp = revenue - cost
        else:
            gp = None
        gm = _safe_div(gp, revenue) if gp is not None and revenue is not None else None
        aov = _safe_div(revenue, orders) if revenue is not None else None
        rows.append({
            "period": period, "orders": orders, "customers": customers,
            "quantity": quantity, "revenue": revenue, "cost": cost,
            "gross_profit": gp, "gross_margin": gm, "avg_order_value": aov,
        })
    return rows


def _compute_dimension_breakdown(df, field_map, kpis, max_categories=20):
    """Compute dimension breakdown for key dimensions."""
    dims = ["region", "channel", "product_category", "customer_segment", "marketing_source"]
    dim_names = {"region": "地区", "channel": "销售渠道", "product_category": "产品类别",
                 "customer_segment": "客户分层", "marketing_source": "营销来源"}
    order_col = field_map.get("order_id")
    cust_col = field_map.get("customer_id")
    qty_col = field_map.get("quantity")
    rev_col = field_map.get("revenue")
    cost_col = field_map.get("total_cost")
    gp_col = field_map.get("gross_profit")
    mkt_col = field_map.get("marketing_cost")
    all_rows = []
    for dim in dims:
        dim_col = field_map.get(dim)
        if not dim_col:
            continue
        dim_label = dim_names.get(dim, dim)
        for val, group in df.groupby(dim_col):
            n = len(group)
            if order_col:
                orders = int(group[order_col].nunique())
            else:
                orders = n
            if cust_col:
                customers = int(group[cust_col].nunique())
            else:
                customers = None
            if qty_col and pd.api.types.is_numeric_dtype(df[qty_col]):
                quantity = float(group[qty_col].sum())
            else:
                quantity = None
            if rev_col and pd.api.types.is_numeric_dtype(df[rev_col]):
                revenue = float(group[rev_col].sum())
            else:
                revenue = None
            if cost_col and pd.api.types.is_numeric_dtype(df[cost_col]):
                cost = float(group[cost_col].sum())
            else:
                cost = None
            if gp_col and pd.api.types.is_numeric_dtype(df[gp_col]):
                gp = float(group[gp_col].sum())
            elif revenue is not None and cost is not None:
                gp = revenue - cost
            else:
                gp = None
            gm = _safe_div(gp, revenue) if gp is not None and revenue is not None else None
            if mkt_col and pd.api.types.is_numeric_dtype(df[mkt_col]):
                mkt = float(group[mkt_col].sum())
            else:
                mkt = None
            if gp is not None and mkt is not None and mkt > 0:
                roi_candidate = _safe_div(gp - mkt, mkt)
            else:
                roi_candidate = None
            all_rows.append({
                "dimension": dim_label, "dimension_value": str(val),
                "orders": orders, "customers": customers, "quantity": quantity,
                "revenue": revenue, "cost": cost, "gross_profit": gp,
                "gross_margin": gm, "marketing_cost": mkt,
                "marketing_roi_candidate": roi_candidate, "record_count": n,
            })
    return all_rows


def _compute_contribution_analysis(df, field_map, date_col, kpis):
    """Compute revenue decline contribution analysis."""
    if not date_col:
        return [{"status": "not_applicable", "reason": "无可用日期字段"}]
    rev_col = field_map.get("revenue")
    if not rev_col or not pd.api.types.is_numeric_dtype(df[rev_col]):
        return [{"status": "not_applicable", "reason": "无可用收入字段"}]
    df_p = df.copy()
    df_p["_period"] = df_p[date_col].dt.to_period("M").astype(str)
    monthly_rev = df_p.groupby("_period")[rev_col].sum()
    if len(monthly_rev) < 2:
        return [{"status": "not_applicable", "reason": "时间周期不足两个"}]
    mom_changes = monthly_rev.pct_change()
    declines = mom_changes[mom_changes < 0]
    if len(declines) == 0:
        return [{"status": "not_applicable", "reason": "未发现收入下降月份"}]
    worst_period = declines.idxmin()
    worst_change = declines.min()
    periods = sorted(monthly_rev.index)
    worst_idx = periods.index(worst_period)
    if worst_idx == 0:
        return [{"status": "not_applicable", "reason": "最大降幅为首月，无基准周期"}]
    prev_period = periods[worst_idx - 1]
    dims_to_check = ["region", "channel", "product_category", "customer_segment"]
    dim_names = {"region": "地区", "channel": "销售渠道", "product_category": "产品类别",
                 "customer_segment": "客户分层"}
    all_contributions = []
    for dim in dims_to_check:
        dim_col = field_map.get(dim)
        if not dim_col:
            continue
        dim_label = dim_names.get(dim, dim)
        prev_data = df_p[df_p["_period"] == prev_period]
        curr_data = df_p[df_p["_period"] == worst_period]
        prev_by_dim = prev_data.groupby(dim_col)[rev_col].sum()
        curr_by_dim = curr_data.groupby(dim_col)[rev_col].sum()
        all_vals = set(list(prev_by_dim.index) + list(curr_by_dim.index))
        total_change = float(monthly_rev[worst_period] - monthly_rev[prev_period])
        contributions = []
        for val in all_vals:
            prev_v = float(prev_by_dim.get(val, 0))
            curr_v = float(curr_by_dim.get(val, 0))
            change = curr_v - prev_v
            contribution_rate = _safe_div(change, abs(total_change)) if total_change != 0 else None
            contributions.append({
                "target_period": worst_period, "base_period": prev_period,
                "dimension": dim_label, "dimension_value": str(val),
                "revenue_change": round(change, 2),
                "contribution_rate": round(contribution_rate, 6) if contribution_rate is not None else None,
                "notes": ""
            })
        contributions.sort(key=lambda x: abs(x["revenue_change"] or 0), reverse=True)
        all_contributions.extend(contributions)
    return {
        "worst_period": worst_period, "base_period": prev_period,
        "total_revenue_change": float(monthly_rev[worst_period] - monthly_rev[prev_period]),
        "mom_change_pct": float(worst_change), "contributions": all_contributions,
    }


# Business output writers

def _write_business_field_mapping(field_mapping, output_dir):
    """Write business_field_mapping.csv."""
    df_map = pd.DataFrame(field_mapping)
    path = os.path.join(output_dir, "business_field_mapping.csv")
    df_map.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def _write_metric_dictionary(kpis, output_dir):
    """Write metric_dictionary.csv."""
    metric_defs = {
        "orders": ("订单量", "订单标识去重数；无订单标识时使用行数", "订单标识", "", "全量数据", "月度", ""),
        "customers": ("客户数", "客户标识去重数", "客户标识", "", "全量数据", "月度", ""),
        "quantity": ("销量", "数量字段求和", "数量", "", "全量数据", "月度", ""),
        "revenue": ("净收入", "收入字段求和", "收入", "", "全量数据", "月度", ""),
        "total_cost": ("总成本", "成本字段求和", "成本", "", "全量数据", "月度", ""),
        "gross_profit": ("毛利润", "优先使用毛利润字段求和；若不存在且收入、成本均存在，则使用收入减成本",
                         "毛利润/收入/成本", "", "全量数据", "月度", ""),
        "gross_margin": ("毛利率", "毛利润总额除以净收入总额", "毛利润/收入", "", "全量数据", "月度", "总额比，不可平均逐行比率"),
        "avg_order_value": ("客单价", "净收入总额除以订单量", "收入/订单量", "", "全量数据", "月度", ""),
        "return_rate": ("退货率", "退货记录数除以订单量", "退货标记/订单量", "", "全量数据", "月度", ""),
        "marketing_cost": ("营销费用", "营销费用字段求和", "营销费用", "", "全量数据", "月度", ""),
        "marketing_roi_candidate": ("营销 ROI 候选值",
                                    "(毛利润总额 - 营销费用总额) / 营销费用总额",
                                    "毛利润/营销费用", "", "全量数据", "月度", "候选口径，需业务确认"),
        "repeat_label_ratio": ("复购标签占比", "复购标签为真的记录数除以有效标签记录数",
                               "复购标签", "", "全量数据", "全量", "标签占比，非已验证的真实复购率"),
        "churn_label_ratio": ("流失标签占比", "流失标签为真的记录数除以有效标签记录数",
                              "流失标签", "", "全量数据", "全量", "标签占比，非已验证的真实流失率"),
    }
    rows = []
    for metric_name, info in metric_defs.items():
        name_cn, formula, source_fields, _, agg_level, time_grain, notes = info
        kpi = kpis.get(metric_name, {})
        value = kpi.get("value")
        status = kpi.get("status", "not_applicable")
        unit = ""
        if metric_name in ("revenue", "total_cost", "gross_profit", "marketing_cost", "avg_order_value"):
            unit = "元"
        elif metric_name in ("gross_margin", "return_rate", "repeat_label_ratio", "churn_label_ratio"):
            unit = "比率"
        elif metric_name in ("orders", "customers"):
            unit = "个"
        elif metric_name == "quantity":
            unit = "件"
        rows.append({
            "metric_name": metric_name, "metric_name_cn": name_cn,
            "status": status, "source_fields": source_fields,
            "formula": formula, "numerator": "", "denominator": "",
            "aggregation_level": agg_level, "time_grain": time_grain,
            "value": value if value is not None else "", "unit": unit,
            "notes": notes,
        })
    df_metrics = pd.DataFrame(rows)
    path = os.path.join(output_dir, "metric_dictionary.csv")
    df_metrics.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def _write_business_kpi_summary(kpis, field_mapping, monthly_data, output_dir, source_file):
    """Write business_kpi_summary.json."""
    summary = OrderedDict()
    summary["skill_version"] = SKILL_VERSION
    summary["upgrade_id"] = UPGRADE_ID
    summary["source_file"] = source_file
    summary["analysis_mode"] = "business_analyst"
    overview = OrderedDict()
    for k, v in kpis.items():
        overview[k] = {
            "value": v.get("value"), "status": v.get("status"),
            "method": v.get("method"), "notes": v.get("notes"),
        }
    summary["overview_kpis"] = overview
    summary["field_mapping"] = field_mapping
    if monthly_data:
        periods = [r["period"] for r in monthly_data]
        summary["trend_summary"] = {"period_count": len(periods), "period_range": periods[0] + " ~ " + periods[-1]}
    else:
        summary["trend_summary"] = {"period_count": 0, "period_range": ""}
    summary["candidate_notes"] = [
        "营销 ROI 为候选口径，公式为 (毛利润总额 - 营销费用总额) / 营销费用总额，需业务确认",
        "复购标签占比和流失标签占比为标签占比，非已验证的真实复购率或流失率",
    ]
    path = os.path.join(output_dir, "business_kpi_summary.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    return path


def _write_monthly_business_metrics(monthly_data, output_dir):
    """Write monthly_business_metrics.csv."""
    if not monthly_data:
        return None
    df_m = pd.DataFrame(monthly_data)
    path = os.path.join(output_dir, "monthly_business_metrics.csv")
    df_m.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def _write_dimension_breakdown(breakdown_data, output_dir):
    """Write dimension_breakdown.csv."""
    if not breakdown_data:
        return None
    df_b = pd.DataFrame(breakdown_data)
    path = os.path.join(output_dir, "dimension_breakdown.csv")
    df_b.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def _write_contribution_analysis(contribution_data, output_dir):
    """Write business_contribution_analysis.csv."""
    if isinstance(contribution_data, list):
        df_c = pd.DataFrame(contribution_data)
    else:
        df_c = pd.DataFrame(contribution_data["contributions"])
    path = os.path.join(output_dir, "business_contribution_analysis.csv")
    df_c.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def _write_business_analysis_report(df, kpis, field_map, date_col, monthly_data,
                                     breakdown_data, contribution_data, output_dir,
                                     source_file, is_full_scan, row_count,
                                     business_rule_result=None, actual_files=None,
                                     anomaly_info=None):
    """Write business_analysis_report.md. Updated for v1.2.5 evidence boundaries."""
    lines = []
    lines.append("# 业务数据分析报告\n")
    lines.append("**源文件**: " + source_file + "\n")
    lines.append("**分析时间**: " + datetime.now().strftime('%Y-%m-%d %H:%M:%S') + "\n")
    lines.append("**版本**: v" + SKILL_VERSION + " (" + UPGRADE_ID + ")\n")
    lines.append("**分析模式**: 业务数据分析师\n")
    lines.append("## 1. 分析范围与数据口径\n")
    lines.append("- 数据行数: " + format(row_count, ','))
    lines.append("- 数据列数: " + str(len(df.columns)))
    lines.append("- 计算方式: " + ('全量计算' if is_full_scan else '抽样计算'))
    if date_col:
        lines.append("- 时间范围: " + str(df[date_col].min()) + " ~ " + str(df[date_col].max()))
    lines.append("")
    lines.append("## 2. 核心经营概览\n")
    lines.append("| 指标 | 数值 | 状态 |")
    lines.append("|------|------|------|")
    overview_items = [
        ("订单量", "orders", "{:,.0f}"), ("客户数", "customers", "{:,.0f}"),
        ("销量", "quantity", "{:,.0f}"), ("净收入", "revenue", "{:,.2f}"),
        ("总成本", "total_cost", "{:,.2f}"), ("毛利润", "gross_profit", "{:,.2f}"),
        ("毛利率", "gross_margin", "{:.6f}"), ("客单价", "avg_order_value", "{:,.4f}"),
        ("营销费用", "marketing_cost", "{:,.2f}"), ("退货率", "return_rate", "{:.6f}"),
        ("营销 ROI 候选值", "marketing_roi_candidate", "{:.6f}"),
        ("复购标签占比", "repeat_label_ratio", "{:.6f}"),
        ("流失标签占比", "churn_label_ratio", "{:.6f}"),
    ]
    for label, key, fmt in overview_items:
        kpi = kpis.get(key, {})
        val = kpi.get("value")
        status = kpi.get("status", "not_applicable")
        if val is not None:
            lines.append("| " + label + " | " + fmt.format(val) + " | " + status + " |")
        else:
            lines.append("| " + label + " | 当前数据无法计算 | " + status + " |")
    lines.append("")
    # v1.2.5: note if anomaly candidates exist that may affect KPIs
    if anomaly_info and anomaly_info.get("anomaly_candidate_count", 0) > 0:
        lines.append("**注意**: 以上 KPI 包含 " + str(anomaly_info["anomaly_candidate_count"]) +
                     " 个异常候选（见数据质量报告），可能影响收入、客单价、时间趋势和地区维度。")
        lines.append("异常候选默认仍计入原始 KPI，未经业务确认不得自动剔除。\n")
    lines.append("## 3. 时间趋势与变化\n")
    if monthly_data:
        lines.append("共 " + str(len(monthly_data)) + " 个周期。\n")
        lines.append("| 周期 | 订单量 | 客户数 | 净收入 | 总成本 | 毛利润 | 毛利率 | 客单价 |")
        lines.append("|------|--------|--------|--------|--------|--------|--------|--------|")
        for r in monthly_data:
            customers_str = format(r['customers'], ',') if r['customers'] is not None else "N/A"
            rev_s = format(r['revenue'], ',.2f') if r['revenue'] is not None else "N/A"
            cost_s = format(r['cost'], ',.2f') if r['cost'] is not None else "N/A"
            gp_s = format(r['gross_profit'], ',.2f') if r['gross_profit'] is not None else "N/A"
            gm_s = format(r['gross_margin'], '.6f') if r['gross_margin'] is not None else "N/A"
            aov_s = format(r['avg_order_value'], ',.2f') if r['avg_order_value'] is not None else "N/A"
            lines.append("| " + r['period'] + " | " + format(r['orders'], ',') + " | " + customers_str + " | " + rev_s + " | " + cost_s + " | " + gp_s + " | " + gm_s + " | " + aov_s + " |")
        lines.append("")
        if len(monthly_data) >= 2:
            lines.append("### 环比变化\n")
            lines.append("| 周期 | 净收入环比 | 订单量环比 |")
            lines.append("|------|------------|------------|")
            for i in range(1, len(monthly_data)):
                prev = monthly_data[i - 1]
                curr = monthly_data[i]
                rev_mom = _safe_div(curr["revenue"] - prev["revenue"], prev["revenue"]) if curr["revenue"] is not None and prev["revenue"] is not None and prev["revenue"] != 0 else None
                ord_mom = _safe_div(curr["orders"] - prev["orders"], prev["orders"]) if prev["orders"] != 0 else None
                rev_s = format(rev_mom * 100, '+.2f') + "%" if rev_mom is not None else "N/A"
                ord_s = format(ord_mom * 100, '+.2f') + "%" if ord_mom is not None else "N/A"
                lines.append("| " + curr['period'] + " | " + rev_s + " | " + ord_s + " |")
            lines.append("")
    else:
        lines.append("无可用日期数据，无法生成时间趋势。\n")
    lines.append("## 4. 地区、渠道、产品和客户维度表现\n")
    if breakdown_data:
        from itertools import groupby
        breakdown_data_sorted = sorted(breakdown_data, key=lambda x: x["dimension"])
        for dim, group in groupby(breakdown_data_sorted, key=lambda x: x["dimension"]):
            items = list(group)
            lines.append("### " + dim + "\n")
            lines.append("| " + dim + " | 订单量 | 净收入 | 毛利润 | 毛利率 | 记录数 |")
            lines.append("|------|--------|--------|--------|--------|--------|")
            for item in items[:20]:
                rev_s = format(item['revenue'], ',.2f') if item['revenue'] is not None else "N/A"
                gp_s = format(item['gross_profit'], ',.2f') if item['gross_profit'] is not None else "N/A"
                gm_s = format(item['gross_margin'], '.6f') if item['gross_margin'] is not None else "N/A"
                orders_s = format(item['orders'], ',') if item['orders'] is not None else "N/A"
                lines.append("| " + str(item['dimension_value']) + " | " + orders_s + " | " + rev_s + " | " + gp_s + " | " + gm_s + " | " + format(item['record_count'], ',') + " |")
            if len(items) > 20:
                lines.append("\n*注：仅展示前 20 项，其余 " + str(len(items) - 20) + " 项见完整 CSV。*\n")
            lines.append("")
    else:
        lines.append("无可用维度数据。\n")
    lines.append("## 5. 关键问题与贡献分析\n")
    if isinstance(contribution_data, dict):
        lines.append("### 收入下降分析\n")
        lines.append("- 最大降幅周期: " + contribution_data['worst_period'])
        lines.append("- 基准周期: " + contribution_data['base_period'])
        lines.append("- 收入变动额: " + format(contribution_data['total_revenue_change'], ',.2f'))
        lines.append("- 环比变动: " + format(contribution_data['mom_change_pct'] * 100, '+.2f') + "%\n")
        if contribution_data["contributions"]:
            lines.append("| 维度 | 维度值 | 收入变动额 | 贡献率 |")
            lines.append("|------|--------|------------|--------|")
            for c in contribution_data["contributions"][:20]:
                cr_s = format(c['contribution_rate'] * 100, '+.2f') + "%" if c['contribution_rate'] is not None else "N/A"
                lines.append("| " + c['dimension'] + " | " + c['dimension_value'] + " | " + format(c['revenue_change'], '+,.2f') + " | " + cr_s + " |")
            lines.append("")
    else:
        for item in contribution_data:
            lines.append("- 贡献分析不可用: " + item.get('reason', '未知') + "\n")
    lines.append("## 6. 业务规则候选一致性检查\n")
    if business_rule_result:
        br = business_rule_result
        if br.get("rule_status") == "computed":
            lines.append("- 规则状态: " + str(br['rule_status']))
            lines.append("- 折扣语义: " + str(br.get('discount_semantic', 'N/A')))
            lines.append("- 基准金额来源: " + str(br.get('base_amount_source', 'N/A')))
            lines.append("- 公式: " + str(br.get('formula', 'N/A')))
            lines.append("- 匹配行: " + str(br['matching_rows']))
            lines.append("- 不匹配行: " + str(br['mismatching_rows']))
            if br.get('match_rate') is not None:
                lines.append("- 匹配率: " + format(br['match_rate'] * 100, '.2f') + "%")
            lines.append("- 实际收入总额: " + format(br['total_actual_revenue'], '.2f'))
            lines.append("- 计算收入总额: " + format(br['total_calculated_revenue'], '.2f'))
            lines.append("- 差异: " + format(br['total_difference'], '.2f'))
            lines.append("")
            lines.append("*注：本检查为候选一致性检查，不匹配结果可能源于字段语义差异或业务口径不同，不代表数据错误。*")
        else:
            lines.append("- 规则状态: " + str(br.get('rule_status', 'not_applicable')))
            if br.get('notes'):
                lines.append("- 说明: " + str(br['notes']))
    else:
        lines.append("未执行（缺少必要字段）。\n")
    lines.append("")
    lines.append("## 7. 建议行动\n")
    suggestions = []
    if isinstance(contribution_data, dict):
        suggestions.append({
            "finding": "在 " + contribution_data['worst_period'] + " 出现收入下降 (" + format(contribution_data['mom_change_pct'] * 100, '+.2f') + "%)",
            "impact": "可能导致整体经营目标达成延迟",
            "action": "重点分析降幅最大的维度，制定针对性改善措施",
            "verify": "下个周期收入恢复情况",
        })
    gm_kpi = kpis.get("gross_margin", {})
    if gm_kpi.get("value") is not None:
        gm = gm_kpi["value"]
        # v1.2.5: no "偏低" without benchmark - report factual value
        suggestions.append({
            "finding": "毛利率为 " + format(gm * 100, '.2f') + "%（样本内事实，无行业基准或目标阈值对比）",
            "impact": "需结合行业基准或历史数据评估盈利能力",
            "action": "建议与行业对标或历史数据对比后判断",
            "verify": "毛利率趋势变化",
        })
    rr_kpi = kpis.get("return_rate", {})
    if rr_kpi.get("value") is not None:
        rr = rr_kpi["value"]
        # v1.2.5: no "偏高" without benchmark - report factual value
        suggestions.append({
            "finding": "退货率为 " + format(rr * 100, '.2f') + "%（样本内记录级退货标记占比，无行业基准或目标阈值对比）",
            "impact": "需结合行业基准或历史数据评估",
            "action": "建议与行业对标或历史数据对比后判断",
            "verify": "退货率变化趋势",
        })
    rp_kpi = kpis.get("repeat_label_ratio", {})
    if rp_kpi.get("value") is not None:
        rp = rp_kpi["value"]
        # v1.2.5: no "偏低" without benchmark
        suggestions.append({
            "finding": "复购标签占比为 " + format(rp * 100, '.2f') + "%（样本内标签占比，非已验证复购率，无基准对比）",
            "impact": "需结合行业基准或历史数据评估客户粘性",
            "action": "建议与行业对标或历史数据对比后判断",
            "verify": "复购标签占比变化",
        })
    if not suggestions:
        suggestions.append({
            "finding": "当前数据未发现明显异常",
            "impact": "经营状况整体平稳",
            "action": "持续监控关键指标变化",
            "verify": "各指标月度趋势",
        })
    for i, s in enumerate(suggestions, 1):
        lines.append("### 建议 " + str(i) + "\n")
        lines.append("- **发现**: " + s['finding'])
        lines.append("- **可能影响**: " + s['impact'])
        lines.append("- **建议动作**: " + s['action'])
        lines.append("- **需验证指标**: " + s['verify'] + "\n")
    lines.append("## 8. 数据限制与待业务确认项\n")
    lines.append("### 数据事实\n")
    lines.append("- 所有核心指标基于原始字段和明确公式直接计算。")
    lines.append("- 字段映射结果见 business_field_mapping.csv。")
    lines.append("")
    lines.append("### 候选口径\n")
    lines.append("- **营销 ROI**: 使用 (毛利润总额 - 营销费用总额) / 营销费用总额 计算，为候选口径，需业务确认。")
    lines.append("- **复购/流失标签**: 标签占比，非已验证的真实复购率或流失率。")
    lines.append("")
    lines.append("### 待业务确认项\n")
    lines.append("- 订单粒度：每行是否代表一个独立订单？")
    lines.append("- 收入是否含税、含运费？")
    lines.append("- 成本范围：是否包含所有直接和间接成本？")
    lines.append("- 退货口径：退货定义和统计范围。")
    lines.append("- 渠道归因规则：多触点归因方式。")
    lines.append("- 营销费用口径：是否包含所有营销相关支出？")
    lines.append("")
    lines.append("## 9. 产物清单\n")
    lines.append("| 文件 | 说明 |")
    lines.append("|------|------|")
    # Dynamically list only files that actually exist in the output directory
    file_descriptions = {
        "analysis_report.md": "通用 CSV 分析报告",
        "data_quality_report.md": "数据质量报告",
        "business_analysis_report.md": "业务数据分析报告（本文件）",
        "business_kpi_summary.json": "业务 KPI 摘要（机器可读）",
        "metric_dictionary.csv": "指标字典",
        "business_field_mapping.csv": "业务字段映射",
        "monthly_business_metrics.csv": "月度经营指标",
        "dimension_breakdown.csv": "维度拆分",
        "business_contribution_analysis.csv": "收入下降贡献分析",
        "summary.json": "通用分析摘要",
        "column_profile.csv": "列画像",
        "business_rule_check.csv": "业务规则检查",
        "run_metadata.json": "运行元数据",
        "correlation_heatmap.png": "相关性热力图",
        "time_series_analysis.png": "收入时间序列图",
        "distributions.png": "数值分布直方图",
        "categorical_distributions.png": "分类分布柱状图",
        "monthly_revenue_trend.png": "月度收入趋势图",
        "dimension_revenue_comparison.png": "地区收入对比图",
    }
    if actual_files:
        listed = set()
        for f in sorted(actual_files):
            basename = os.path.basename(f)
            if basename not in listed:
                listed.add(basename)
                desc = file_descriptions.get(basename, "生成文件")
                lines.append("| " + basename + " | " + desc + " |")
    else:
        # Fallback: scan the output directory
        if output_dir and os.path.isdir(output_dir):
            for f in sorted(os.listdir(output_dir)):
                fp = os.path.join(output_dir, f)
                if os.path.isfile(fp):
                    desc = file_descriptions.get(f, "生成文件")
                    lines.append("| " + f + " | " + desc + " |")
    lines.append("")
    report = "\n".join(lines)
    path = os.path.join(output_dir, "business_analysis_report.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(report)
    return path



# ============================================================
# v1.3.0 - Marketing Analyst Submode Functions
# ============================================================

# v1.3.0 - Marketing Analyst Submode Functions

# Marketing trigger keywords
MARKETING_TRIGGER_KEYWORDS = [
    "营销漏斗", "投放分析", "活动效果", "渠道转化",
    "广告效果", "a/b 测试", "ab测试", "实验组",
]

# Marketing session/event stage semantics
MARKETING_STAGE_SEMANTICS = {"add_to_cart", "checkout_started", "payment_success"}

# Marketing dimension semantics
MARKETING_DIMENSION_SEMANTICS = {"campaign", "traffic_source", "experiment_group"}

# Marketing aggregate metric semantics
MARKETING_AGGREGATE_METRICS = {"impressions", "clicks", "conversions", "ad_cost", "revenue"}


def _detect_marketing_mode(df, field_map, user_intent=""):
    """Detect if data has marketing semantics and should enter marketing_analyst submode.

    Returns (is_marketing: bool, grain: str, reason: str).
    grain is one of: session_event, campaign_aggregate, unsupported.
    """
    intent_lower = user_intent.lower()

    # Collect available marketing semantics from field_map
    available_semantics = set()
    for sem_key, sem_val in field_map.items():
        available_semantics.add(sem_key)

    # Check for session/event stage fields
    has_stage = bool(available_semantics & MARKETING_STAGE_SEMANTICS)
    has_dimension = bool(available_semantics & MARKETING_DIMENSION_SEMANTICS)
    has_aggregate_metrics = len(available_semantics & MARKETING_AGGREGATE_METRICS)

    # Check for explicit marketing intent
    has_marketing_intent = any(kw in intent_lower for kw in MARKETING_TRIGGER_KEYWORDS)

    # Determine grain
    if has_stage and has_dimension:
        return True, "session_event", "检测到会话阶段字段和营销维度字段"
    elif has_dimension and has_aggregate_metrics >= 3:
        return True, "campaign_aggregate", "检测到营销维度和聚合指标字段"
    elif has_marketing_intent:
        if has_stage or has_dimension or has_aggregate_metrics >= 1:
            return True, "unsupported", "显式营销请求但必要字段不足"
        return False, "", ""

    return False, "", ""


def _parse_payment_status(series, field_type="payment"):
    """Parse payment_success-like series into True/False/NaN.

    Supports: 1, 0, true, false, yes, no (case-insensitive).
    For payment_success fields, also supports 'paid'.
    For add_to_cart/checkout_started fields, 'paid' is treated as invalid.
    Unparseable non-empty values are recorded as NaN (will be tracked as invalid).
    Returns (parsed_series, invalid_mask) where invalid_mask has True for unparseable non-empty values.
    """
    result = pd.Series([np.nan] * len(series), index=series.index)
    invalid = pd.Series([False] * len(series), index=series.index)
    if series.dtype == bool:
        return series.astype(float), invalid
    if pd.api.types.is_numeric_dtype(series):
        result = series.astype(float)
        result = result.map({1.0: 1.0, 0.0: 0.0, 1: 1.0, 0: 0.0})
        return result, invalid
    str_s = series.astype(str).str.strip().str.lower()
    true_vals = {"true", "yes", "y", "1", "1.0"}
    false_vals = {"false", "no", "n", "0", "0.0"}
    if field_type == "payment":
        true_vals.add("paid")
    for i in str_s.index:
        val = str_s[i]
        if val in true_vals:
            result.loc[i] = 1.0
        elif val in false_vals:
            result.loc[i] = 0.0
        elif val == "" or val == "nan" or val == "none":
            pass  # leave as NaN
        else:
            invalid.loc[i] = True  # unparseable
    return result, invalid


def _build_marketing_field_mapping(df, field_map):
    """Build marketing-specific field mapping with quality stats.

    Returns list of dicts with: marketing_semantic, source_column, match_method,
    data_type, available, valid_count, missing_count, invalid_count, notes.
    """
    # Define all marketing semantics we want to track
    marketing_semantics = [
        ("session_id", "会话ID"),
        ("session_time", "访问时间"),
        ("campaign", "营销活动"),
        ("traffic_source", "流量来源"),
        ("experiment_group", "实验组"),
        ("add_to_cart", "是否加购"),
        ("checkout_started", "是否发起结算"),
        ("payment_success", "是否支付"),
        ("order_amount", "订单金额"),
        ("conversion_value", "转化价值"),
        ("ad_cost", "广告成本"),
        ("impressions", "曝光"),
        ("clicks", "点击"),
        ("conversions", "转化"),
    ]

    rows = []
    for sem_key, sem_cn in marketing_semantics:
        source_col = field_map.get(sem_key)
        if source_col and source_col in df.columns:
            col_data = df[source_col]
            total = len(df)
            missing = int(col_data.isna().sum())
            # For boolean/payment fields, check invalid values
            if sem_key in ("add_to_cart", "checkout_started", "payment_success"):
                ft = "payment" if sem_key == "payment_success" else "stage"
                _, invalid_mask = _parse_payment_status(col_data, field_type=ft)
                invalid_count = int(invalid_mask.sum())
                valid_count = total - missing - invalid_count
            else:
                invalid_count = 0
                valid_count = total - missing
            rows.append({
                "marketing_semantic": sem_cn,
                "source_column": source_col,
                "match_method": "exact_match",
                "data_type": str(col_data.dtype),
                "available": True,
                "valid_count": valid_count,
                "missing_count": missing,
                "invalid_count": invalid_count,
                "notes": ""
            })
        else:
            rows.append({
                "marketing_semantic": sem_cn,
                "source_column": "",
                "match_method": "not_mapped",
                "data_type": "",
                "available": False,
                "valid_count": 0,
                "missing_count": 0,
                "invalid_count": 0,
                "notes": "未匹配到源列"
            })
    return rows


def _compute_marketing_funnel(df, field_map, grain):
    """Compute marketing funnel metrics.

    For session_event grain: 会话 -> 加购 -> 发起结算 -> 支付
    For campaign_aggregate grain: 曝光 -> 点击 -> 转化
    For unsupported: not_applicable

    Returns list of dicts with funnel step data.
    """
    if grain == "unsupported":
        return [{
            "marketing_data_grain": "unsupported",
            "step_order": 0,
            "step_name": "N/A",
            "source_semantic": "N/A",
            "numerator": "",
            "denominator": "",
            "conversion_rate": "",
            "overall_conversion_rate": "",
            "status": "not_applicable",
            "quality_notes": "必要字段不足，无法构建营销漏斗"
        }]

    funnel_steps = []

    if grain == "session_event":
        session_col = field_map.get("session_id")
        if session_col and session_col in df.columns:
            total_sessions = int(df[session_col].nunique())
            base_label = "会话"
            base_source = "会话ID去重"
        else:
            total_sessions = len(df)
            base_label = "行数"
            base_source = "行数（无会话标识，粒度退化）"

        # Step 1: Base (sessions)
        qn = ""
        if not session_col or session_col not in df.columns:
            qn = "无会话标识字段，漏斗粒度退化为行数"
        funnel_steps.append({
            "marketing_data_grain": "session_event",
            "step_order": 1,
            "step_name": base_label,
            "source_semantic": base_source,
            "numerator": total_sessions,
            "denominator": total_sessions,
            "conversion_rate": 1.0,
            "overall_conversion_rate": 1.0,
            "status": "computed",
            "quality_notes": qn
        })

        # Step 2: Add to cart
        atc_col = field_map.get("add_to_cart")
        if atc_col and atc_col in df.columns:
            atc_parsed, atc_invalid = _parse_payment_status(df[atc_col], field_type="stage")
            if session_col and session_col in df.columns:
                atc_sessions = int(df.loc[atc_parsed == True, session_col].nunique())
            else:
                atc_sessions = int((atc_parsed == True).sum())
            atc_invalid_count = int(atc_invalid.sum())
            atc_rate = atc_sessions / total_sessions if total_sessions > 0 else None
            qn = ""
            if atc_invalid_count > 0:
                qn = f"add_to_cart有{atc_invalid_count}个不可解析值"
            if atc_sessions > total_sessions:
                qn = (qn + "; " if qn else "") + "加购会话数大于总会话数，可能存在数据质量问题"
            funnel_steps.append({
                "marketing_data_grain": "session_event",
                "step_order": 2,
                "step_name": "加购",
                "source_semantic": "add_to_cart",
                "numerator": atc_sessions,
                "denominator": total_sessions,
                "conversion_rate": atc_rate,
                "overall_conversion_rate": atc_rate,
                "status": "computed" if atc_invalid_count == 0 else "degraded",
                "quality_notes": qn
            })
        else:
            funnel_steps.append({
                "marketing_data_grain": "session_event",
                "step_order": 2,
                "step_name": "加购",
                "source_semantic": "add_to_cart",
                "numerator": "",
                "denominator": "",
                "conversion_rate": "",
                "overall_conversion_rate": "",
                "status": "not_applicable",
                "quality_notes": "缺少add_to_cart字段"
            })

        # Step 3: Checkout started
        co_col = field_map.get("checkout_started")
        if co_col and co_col in df.columns:
            co_parsed, co_invalid = _parse_payment_status(df[co_col], field_type="stage")
            if session_col and session_col in df.columns:
                co_sessions = int(df.loc[co_parsed == True, session_col].nunique())
            else:
                co_sessions = int((co_parsed == True).sum())
            co_invalid_count = int(co_invalid.sum())
            atc_count = funnel_steps[1]["numerator"]
            if isinstance(atc_count, (int, float)) and atc_count > 0:
                co_rate = co_sessions / atc_count
            else:
                co_rate = None
            overall_rate = co_sessions / total_sessions if total_sessions > 0 else None
            qn = ""
            if co_invalid_count > 0:
                qn = f"checkout_started有{co_invalid_count}个不可解析值"
            if isinstance(atc_count, (int, float)) and co_sessions > atc_count:
                qn = (qn + "; " if qn else "") + "结算会话数大于加购会话数，可能存在数据质量问题"
            funnel_steps.append({
                "marketing_data_grain": "session_event",
                "step_order": 3,
                "step_name": "发起结算",
                "source_semantic": "checkout_started",
                "numerator": co_sessions,
                "denominator": atc_count if isinstance(atc_count, (int, float)) else "",
                "conversion_rate": co_rate,
                "overall_conversion_rate": overall_rate,
                "status": "computed" if co_invalid_count == 0 else "degraded",
                "quality_notes": qn
            })
        else:
            funnel_steps.append({
                "marketing_data_grain": "session_event",
                "step_order": 3,
                "step_name": "发起结算",
                "source_semantic": "checkout_started",
                "numerator": "",
                "denominator": "",
                "conversion_rate": "",
                "overall_conversion_rate": "",
                "status": "not_applicable",
                "quality_notes": "缺少checkout_started字段"
            })

        # Step 4: Payment success
        pm_col = field_map.get("payment_success")
        if pm_col and pm_col in df.columns:
            pm_parsed, pm_invalid = _parse_payment_status(df[pm_col], field_type="payment")
            if session_col and session_col in df.columns:
                pm_sessions = int(df.loc[pm_parsed == True, session_col].nunique())
            else:
                pm_sessions = int((pm_parsed == True).sum())
            pm_invalid_count = int(pm_invalid.sum())
            co_count = funnel_steps[2]["numerator"]
            if isinstance(co_count, (int, float)) and co_count > 0:
                pm_rate = pm_sessions / co_count
            else:
                pm_rate = None
            overall_rate = pm_sessions / total_sessions if total_sessions > 0 else None
            qn = ""
            if pm_invalid_count > 0:
                qn = f"payment_success有{pm_invalid_count}个不可解析值"
            if isinstance(co_count, (int, float)) and pm_sessions > co_count:
                qn = (qn + "; " if qn else "") + "支付会话数大于结算会话数，可能存在数据质量问题"
            funnel_steps.append({
                "marketing_data_grain": "session_event",
                "step_order": 4,
                "step_name": "支付",
                "source_semantic": "payment_success",
                "numerator": pm_sessions,
                "denominator": co_count if isinstance(co_count, (int, float)) else "",
                "conversion_rate": pm_rate,
                "overall_conversion_rate": overall_rate,
                "status": "computed" if pm_invalid_count == 0 else "degraded",
                "quality_notes": qn
            })
        else:
            funnel_steps.append({
                "marketing_data_grain": "session_event",
                "step_order": 4,
                "step_name": "支付",
                "source_semantic": "payment_success",
                "numerator": "",
                "denominator": "",
                "conversion_rate": "",
                "overall_conversion_rate": "",
                "status": "not_applicable",
                "quality_notes": "缺少payment_success字段"
            })

    elif grain == "campaign_aggregate":
        imp_col = field_map.get("impressions")
        clk_col = field_map.get("clicks")
        cv_col = field_map.get("conversions")

        # Step 1: Impressions
        if imp_col:
            impressions_total = int(pd.to_numeric(df[imp_col], errors="coerce").sum())
            funnel_steps.append({
                "marketing_data_grain": "campaign_aggregate",
                "step_order": 1,
                "step_name": "曝光",
                "source_semantic": "impressions",
                "numerator": impressions_total,
                "denominator": impressions_total,
                "conversion_rate": 1.0,
                "overall_conversion_rate": 1.0,
                "status": "computed",
                "quality_notes": ""
            })
        else:
            funnel_steps.append({
                "marketing_data_grain": "campaign_aggregate",
                "step_order": 1,
                "step_name": "曝光",
                "source_semantic": "impressions",
                "numerator": "",
                "denominator": "",
                "conversion_rate": "",
                "overall_conversion_rate": "",
                "status": "not_applicable",
                "quality_notes": "缺少impressions字段"
            })

        # Step 2: Clicks
        if clk_col:
            clicks_total = int(pd.to_numeric(df[clk_col], errors="coerce").sum())
            imp_total = funnel_steps[0]["numerator"]
            if isinstance(imp_total, (int, float)) and imp_total > 0:
                ctr = clicks_total / imp_total
            else:
                ctr = None
            funnel_steps.append({
                "marketing_data_grain": "campaign_aggregate",
                "step_order": 2,
                "step_name": "点击",
                "source_semantic": "clicks",
                "numerator": clicks_total,
                "denominator": imp_total if isinstance(imp_total, (int, float)) else "",
                "conversion_rate": ctr,
                "overall_conversion_rate": ctr,
                "status": "computed",
                "quality_notes": ""
            })
        else:
            funnel_steps.append({
                "marketing_data_grain": "campaign_aggregate",
                "step_order": 2,
                "step_name": "点击",
                "source_semantic": "clicks",
                "numerator": "",
                "denominator": "",
                "conversion_rate": "",
                "overall_conversion_rate": "",
                "status": "not_applicable",
                "quality_notes": "缺少clicks字段"
            })

        # Step 3: Conversions
        if cv_col:
            cv_total = int(pd.to_numeric(df[cv_col], errors="coerce").sum())
            clk_total = funnel_steps[1]["numerator"]
            if isinstance(clk_total, (int, float)) and clk_total > 0:
                cvr = cv_total / clk_total
            else:
                cvr = None
            funnel_steps.append({
                "marketing_data_grain": "campaign_aggregate",
                "step_order": 3,
                "step_name": "转化",
                "source_semantic": "conversions",
                "numerator": cv_total,
                "denominator": clk_total if isinstance(clk_total, (int, float)) else "",
                "conversion_rate": cvr,
                "overall_conversion_rate": cvr,
                "status": "computed",
                "quality_notes": ""
            })
        else:
            funnel_steps.append({
                "marketing_data_grain": "campaign_aggregate",
                "step_order": 3,
                "step_name": "转化",
                "source_semantic": "conversions",
                "numerator": "",
                "denominator": "",
                "conversion_rate": "",
                "overall_conversion_rate": "",
                "status": "not_applicable",
                "quality_notes": "缺少conversions字段"
            })

    return funnel_steps


def _compute_campaign_performance(df, field_map, grain):
    """Compute campaign/channel performance metrics.

    For session_event: output by campaign and traffic_source.
    For campaign_aggregate: output by campaign and channel.
    For unsupported: not_applicable.

    Returns list of dicts.
    """
    if grain == "unsupported":
        return [{
            "marketing_data_grain": "unsupported",
            "dimension_type": "N/A",
            "dimension_value": "N/A",
            "base_volume": "",
            "intermediate_volume": "",
            "conversion_volume": "",
            "paid_sessions": "",
            "conversion_rate": "",
            "paid_order_amount": "",
            "conversion_value": "",
            "ad_cost": "",
            "observed_roas_candidate": "",
            "status": "not_applicable",
            "notes": "必要字段不足，无法计算活动表现"
        }]

    rows = []
    session_col = field_map.get("session_id")
    pm_col = field_map.get("payment_success")
    oa_col = field_map.get("order_amount")
    cv_col = field_map.get("conversion_value")
    ac_col = field_map.get("ad_cost")

    if grain == "session_event":
        # Determine if payment status is available
        pm_available = False
        pm_has_parseable = False
        if pm_col:
            # Check if any group has parseable payment values
            pm_has_parseable = _parse_payment_status(df[pm_col], field_type="payment")[0].notna().any()
            pm_available = True

        # By campaign
        camp_col = field_map.get("campaign")
        if camp_col and camp_col in df.columns:
            for camp_val, group in df.groupby(camp_col):
                if session_col and session_col in df.columns:
                    base_vol = int(group[session_col].nunique())
                else:
                    base_vol = len(group)
                # v1.3.3: When no payment_success field, all payment fields are not_applicable
                if not pm_available or not pm_has_parseable:
                    rows.append({
                        "marketing_data_grain": "session_event",
                        "dimension_type": "营销活动",
                        "dimension_value": str(camp_val),
                        "base_volume": base_vol,
                        "intermediate_volume": "",
                        "conversion_volume": "",
                        "paid_sessions": "",
                        "conversion_rate": "",
                        "paid_order_amount": "",
                        "conversion_value": "",
                        "ad_cost": float(pd.to_numeric(group[ac_col], errors="coerce").sum()) if ac_col else 0.0,
                        "observed_roas_candidate": "",
                        "status": "not_applicable",
                        "notes": "缺少可用支付状态，无法采用支付成功口径；广告成本按行求和依赖行级成本可累加的业务口径"
                    })
                    continue
                # Paid sessions
                pm_parsed, pm_invalid = _parse_payment_status(group[pm_col], field_type="payment")
                if session_col and session_col in df.columns:
                    paid_sessions = int(group.loc[pm_parsed == True, session_col].nunique())
                else:
                    paid_sessions = int((pm_parsed == True).sum())
                # Order amount (paid only) — use group, not full df
                paid_mask = pm_parsed == True
                paid_amount = 0.0
                if oa_col:
                    paid_amount = float(pd.to_numeric(group.loc[paid_mask, oa_col], errors="coerce").sum())
                # Conversion value — use group AND same paid mask (v1.3.2 fix)
                conv_val = 0.0
                if cv_col:
                    conv_val = float(pd.to_numeric(group.loc[paid_mask, cv_col], errors="coerce").sum())
                # Ad cost — use group, not full df
                ad_cost = 0.0
                if ac_col:
                    ad_cost = float(pd.to_numeric(group[ac_col], errors="coerce").sum())
                # Conversion rate
                conv_rate = paid_sessions / base_vol if base_vol > 0 else None
                # ROAS candidate
                roas = conv_val / ad_cost if ad_cost > 0 else None
                rows.append({
                    "marketing_data_grain": "session_event",
                    "dimension_type": "营销活动",
                    "dimension_value": str(camp_val),
                    "base_volume": base_vol,
                    "intermediate_volume": "",
                    "conversion_volume": paid_sessions,
                    "paid_sessions": paid_sessions,
                    "conversion_rate": conv_rate,
                    "paid_order_amount": paid_amount,
                    "conversion_value": conv_val,
                    "ad_cost": ad_cost,
                    "observed_roas_candidate": roas,
                    "status": "computed",
                    "notes": "observed_roas_candidate不代表增量、因果归因或已确认ROI；广告成本按行求和依赖行级成本可累加的业务口径"
                })

        # By traffic_source
        ts_col = field_map.get("traffic_source")
        if ts_col and ts_col in df.columns:
            for ts_val, group in df.groupby(ts_col):
                if session_col and session_col in df.columns:
                    base_vol = int(group[session_col].nunique())
                else:
                    base_vol = len(group)
                # v1.3.3: When no payment_success field, all payment fields are not_applicable
                if not pm_available or not pm_has_parseable:
                    rows.append({
                        "marketing_data_grain": "session_event",
                        "dimension_type": "流量来源",
                        "dimension_value": str(ts_val),
                        "base_volume": base_vol,
                        "intermediate_volume": "",
                        "conversion_volume": "",
                        "paid_sessions": "",
                        "conversion_rate": "",
                        "paid_order_amount": "",
                        "conversion_value": "",
                        "ad_cost": float(pd.to_numeric(group[ac_col], errors="coerce").sum()) if ac_col else 0.0,
                        "observed_roas_candidate": "",
                        "status": "not_applicable",
                        "notes": "缺少可用支付状态，无法采用支付成功口径；广告成本按行求和依赖行级成本可累加的业务口径"
                    })
                    continue
                pm_parsed, pm_invalid = _parse_payment_status(group[pm_col], field_type="payment")
                if session_col and session_col in df.columns:
                    paid_sessions = int(group.loc[pm_parsed == True, session_col].nunique())
                else:
                    paid_sessions = int((pm_parsed == True).sum())
                paid_mask = pm_parsed == True
                paid_amount = 0.0
                if oa_col:
                    paid_amount = float(pd.to_numeric(group.loc[paid_mask, oa_col], errors="coerce").sum())
                conv_val = 0.0
                if cv_col:
                    conv_val = float(pd.to_numeric(group.loc[paid_mask, cv_col], errors="coerce").sum())
                ad_cost = 0.0
                if ac_col:
                    ad_cost = float(pd.to_numeric(group[ac_col], errors="coerce").sum())
                conv_rate = paid_sessions / base_vol if base_vol > 0 else None
                roas = conv_val / ad_cost if ad_cost > 0 else None
                rows.append({
                    "marketing_data_grain": "session_event",
                    "dimension_type": "流量来源",
                    "dimension_value": str(ts_val),
                    "base_volume": base_vol,
                    "intermediate_volume": "",
                    "conversion_volume": paid_sessions,
                    "paid_sessions": paid_sessions,
                    "conversion_rate": conv_rate,
                    "paid_order_amount": paid_amount,
                    "conversion_value": conv_val,
                    "ad_cost": ad_cost,
                    "observed_roas_candidate": roas,
                    "status": "computed",
                    "notes": "observed_roas_candidate不代表增量、因果归因或已确认ROI；广告成本按行求和依赖行级成本可累加的业务口径"
                })

    elif grain == "campaign_aggregate":
        camp_col = field_map.get("campaign")
        ch_col = field_map.get("channel")
        imp_col = field_map.get("impressions")
        clk_col = field_map.get("clicks")
        cv_col_agg = field_map.get("conversions")
        rev_col = field_map.get("revenue")
        ac_col_agg = field_map.get("ad_cost")

        # By campaign
        if camp_col and camp_col in df.columns:
            for camp_val, group in df.groupby(camp_col):
                base_vol = int(pd.to_numeric(group[imp_col], errors="coerce").sum()) if imp_col else len(group)
                inter_vol = int(pd.to_numeric(group[clk_col], errors="coerce").sum()) if clk_col else ""
                conv_vol = int(pd.to_numeric(group[cv_col_agg], errors="coerce").sum()) if cv_col_agg else ""
                conv_val = float(pd.to_numeric(group[rev_col], errors="coerce").sum()) if rev_col else 0.0
                ad_cost = float(pd.to_numeric(group[ac_col_agg], errors="coerce").sum()) if ac_col_agg else 0.0
                conv_rate = conv_vol / inter_vol if isinstance(inter_vol, (int, float)) and inter_vol > 0 else None
                roas = conv_val / ad_cost if ad_cost > 0 else None
                rows.append({
                    "marketing_data_grain": "campaign_aggregate",
                    "dimension_type": "营销活动",
                    "dimension_value": str(camp_val),
                    "base_volume": base_vol,
                    "intermediate_volume": inter_vol,
                    "conversion_volume": conv_vol,
                    "paid_sessions": "",
                    "conversion_rate": conv_rate,
                    "paid_order_amount": "",
                    "conversion_value": conv_val,
                    "ad_cost": ad_cost,
                    "observed_roas_candidate": roas,
                    "status": "computed",
                    "notes": "observed_roas_candidate不代表增量、因果归因或已确认ROI；广告成本按行求和依赖行级成本可累加的业务口径"
                })

        # By channel
        if ch_col and ch_col in df.columns:
            for ch_val, group in df.groupby(ch_col):
                base_vol = int(pd.to_numeric(group[imp_col], errors="coerce").sum()) if imp_col else len(group)
                inter_vol = int(pd.to_numeric(group[clk_col], errors="coerce").sum()) if clk_col else ""
                conv_vol = int(pd.to_numeric(group[cv_col_agg], errors="coerce").sum()) if cv_col_agg else ""
                conv_val = float(pd.to_numeric(group[rev_col], errors="coerce").sum()) if rev_col else 0.0
                ad_cost = float(pd.to_numeric(group[ac_col_agg], errors="coerce").sum()) if ac_col_agg else 0.0
                conv_rate = conv_vol / inter_vol if isinstance(inter_vol, (int, float)) and inter_vol > 0 else None
                roas = conv_val / ad_cost if ad_cost > 0 else None
                rows.append({
                    "marketing_data_grain": "campaign_aggregate",
                    "dimension_type": "渠道",
                    "dimension_value": str(ch_val),
                    "base_volume": base_vol,
                    "intermediate_volume": inter_vol,
                    "conversion_volume": conv_vol,
                    "paid_sessions": "",
                    "conversion_rate": conv_rate,
                    "paid_order_amount": "",
                    "conversion_value": conv_val,
                    "ad_cost": ad_cost,
                    "observed_roas_candidate": roas,
                    "status": "computed",
                    "notes": "observed_roas_candidate不代表增量、因果归因或已确认ROI；广告成本按行求和依赖行级成本可累加的业务口径"
                })

    return rows


def _compute_ab_comparison(df, field_map, grain):
    """Compute A/B experiment comparison.

    Returns list of dicts with observational group comparison.
    v1.3.0 does NOT perform statistical significance tests.
    """
    exp_col = field_map.get("experiment_group")
    if not exp_col or exp_col not in df.columns:
        return [{
            "experiment_group": "not_applicable",
            "reference_group": "",
            "metric": "N/A",
            "group_value": "",
            "reference_value": "",
            "absolute_difference": "",
            "relative_difference": "",
            "sample_size": "",
            "metric_numerator": "",
            "metric_denominator": "",
            "statistical_test_status": "not_run",
            "evidence_status": "observational_only",
            "causal_conclusion": "not_supported",
            "notes": "缺少实验组字段，无法进行A/B比较"
        }]

    groups = df[exp_col].unique()
    if len(groups) < 2:
        return [{
            "experiment_group": "not_applicable",
            "reference_group": "",
            "metric": "N/A",
            "group_value": "",
            "reference_value": "",
            "absolute_difference": "",
            "relative_difference": "",
            "sample_size": "",
            "metric_numerator": "",
            "metric_denominator": "",
            "statistical_test_status": "not_run",
            "evidence_status": "observational_only",
            "causal_conclusion": "not_supported",
            "notes": f"实验组字段只有{len(groups)}个唯一值，无法进行组间比较"
        }]

    session_col = field_map.get("session_id")
    pm_col = field_map.get("payment_success")

    # Define metrics to compare
    metrics = []
    if pm_col:
        metrics.append(("支付率", "payment_success", pm_col))

    rows = []
    group_list = sorted([str(g) for g in groups])
    ref_group = group_list[0]

    for metric_name, metric_key, metric_col in metrics:
        for g in group_list:
            if g == ref_group:
                continue
            group_mask = df[exp_col].astype(str).str.strip() == g
            ref_mask = df[exp_col].astype(str).str.strip() == ref_group

            group_size = int(group_mask.sum())
            ref_size = int(ref_mask.sum())

            if metric_key == "payment_success":
                pm_parsed_g, _ = _parse_payment_status(df.loc[group_mask, pm_col], field_type="payment")
                pm_parsed_r, _ = _parse_payment_status(df.loc[ref_mask, pm_col], field_type="payment")
                if session_col and session_col in df.columns:
                    g_paid = int(df.loc[group_mask & (pm_parsed_g == True), session_col].nunique())
                    r_paid = int(df.loc[ref_mask & (pm_parsed_r == True), session_col].nunique())
                    g_denom = int(df.loc[group_mask, session_col].nunique())
                    r_denom = int(df.loc[ref_mask, session_col].nunique())
                else:
                    g_paid = int((pm_parsed_g == True).sum())
                    r_paid = int((pm_parsed_r == True).sum())
                    g_denom = group_size
                    r_denom = ref_size

                g_rate = g_paid / g_denom if g_denom > 0 else None
                r_rate = r_paid / r_denom if r_denom > 0 else None
                abs_diff = (g_rate - r_rate) if g_rate is not None and r_rate is not None else None
                rel_diff = (abs_diff / r_rate) if abs_diff is not None and r_rate and r_rate != 0 else None

                rows.append({
                    "experiment_group": g,
                    "reference_group": ref_group,
                    "metric": metric_name,
                    "group_value": g_rate,
                    "reference_value": r_rate,
                    "absolute_difference": abs_diff,
                    "relative_difference": rel_diff,
                    "sample_size": f"实验组{g_denom}/对照组{r_denom}",
                    "metric_numerator": g_paid,
                    "metric_denominator": g_denom,
                    "statistical_test_status": "not_run",
                    "evidence_status": "observational_only",
                    "causal_conclusion": "not_supported",
                    "notes": "v1.3.0默认不执行统计显著性检验；观察差异不代表因果效应"
                })

    return rows


def _write_marketing_field_mapping(mapping_data, output_dir):
    """Write marketing_field_mapping.csv."""
    df_map = pd.DataFrame(mapping_data)
    path = os.path.join(output_dir, "marketing_field_mapping.csv")
    df_map.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def _write_marketing_funnel_metrics(funnel_data, output_dir):
    """Write marketing_funnel_metrics.csv."""
    df_funnel = pd.DataFrame(funnel_data)
    path = os.path.join(output_dir, "marketing_funnel_metrics.csv")
    df_funnel.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def _write_marketing_campaign_performance(perf_data, output_dir):
    """Write marketing_campaign_performance.csv."""
    df_perf = pd.DataFrame(perf_data)
    path = os.path.join(output_dir, "marketing_campaign_performance.csv")
    df_perf.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def _write_marketing_ab_comparison(ab_data, output_dir):
    """Write marketing_ab_comparison.csv."""
    df_ab = pd.DataFrame(ab_data)
    path = os.path.join(output_dir, "marketing_ab_comparison.csv")
    df_ab.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def _write_marketing_analysis_report(df, field_map, grain, funnel_data, perf_data,
                                      ab_data, output_dir, source_file, is_full_scan,
                                      row_count, marketing_field_mapping_data):
    """Write marketing_analysis_report.md.

    Distinguishes: data facts, observational differences, 口径 assumptions,
    data quality limitations, items needing business confirmation.
    No "行业中等偏低", "统计显著", "显著优于", "方案获胜", "因果提升" without
    external benchmarks or explicit statistical tests.
    """
    lines = []
    lines.append("# 营销结构化分析报告\n")
    lines.append("**源文件**: " + source_file + "\n")
    lines.append("**分析时间**: " + datetime.now().strftime('%Y-%m-%d %H:%M:%S') + "\n")
    lines.append("**版本**: v" + SKILL_VERSION + " (" + UPGRADE_ID + ")\n")
    lines.append("**分析模式**: 业务数据分析师 - 营销结构化分析\n")
    lines.append("## 1. 数据概况\n")
    lines.append("- 数据行数: " + format(row_count, ','))
    lines.append("- 数据列数: " + str(len(df.columns)))
    lines.append("- 计算方式: " + ('全量计算' if is_full_scan else '抽样计算'))
    lines.append("- 营销数据粒度: " + grain)
    lines.append("")

    # Field mapping summary
    lines.append("## 2. 营销字段映射\n")
    lines.append("| 营销语义 | 源列 | 匹配方式 | 有效数 | 缺失数 | 无效数 |")
    lines.append("|----------|------|----------|--------|--------|--------|")
    for m in marketing_field_mapping_data:
        lines.append(f"| {m['marketing_semantic']} | {m['source_column'] or '-'} | {m['match_method']} | {m['valid_count']} | {m['missing_count']} | {m['invalid_count']} |")
    lines.append("")

    # Funnel
    lines.append("## 3. 营销漏斗\n")
    if funnel_data and funnel_data[0].get("status") != "not_applicable":
        lines.append("| 步骤 | 阶段 | 分子 | 分母 | 转化率 | 整体转化率 | 状态 | 质量说明 |")
        lines.append("|------|------|------|------|--------|------------|------|----------|")
        for step in funnel_data:
            cr = format(step['conversion_rate'], '.4f') if isinstance(step['conversion_rate'], (int, float)) else "-"
            ocr = format(step['overall_conversion_rate'], '.4f') if isinstance(step['overall_conversion_rate'], (int, float)) else "-"
            lines.append(f"| {step['step_order']} | {step['step_name']} | {step['numerator']} | {step['denominator']} | {cr} | {ocr} | {step['status']} | {step['quality_notes']} |")
    else:
        lines.append("漏斗不可用：" + (funnel_data[0].get("quality_notes", "必要字段不足") if funnel_data else "未知") + "\n")
    lines.append("")

    # Campaign performance
    lines.append("## 4. 活动/渠道表现\n")
    if perf_data and perf_data[0].get("status") != "not_applicable":
        lines.append("| 维度 | 维度值 | 基础量 | 中间量 | 转化量 | 支付会话 | 转化率 | 支付金额 | 转化价值 | 广告成本 | 观察ROAS候选 |")
        lines.append("|------|--------|--------|--------|--------|----------|--------|----------|----------|----------|--------------|")
        for p in perf_data:
            cr = format(p['conversion_rate'], '.4f') if isinstance(p['conversion_rate'], (int, float)) else "-"
            roas = format(p['observed_roas_candidate'], '.4f') if isinstance(p['observed_roas_candidate'], (int, float)) else "-"
            lines.append(f"| {p['dimension_type']} | {p['dimension_value']} | {p['base_volume']} | {p['intermediate_volume']} | {p['conversion_volume']} | {p['paid_sessions']} | {cr} | {p['paid_order_amount']} | {p['conversion_value']} | {p['ad_cost']} | {roas} |")
        lines.append("")
        lines.append("*注：observed_roas_candidate不代表增量、因果归因或已确认ROI；广告成本按行求和依赖行级成本可累加的业务口径。*\n")
    else:
        lines.append("活动表现不可用：" + (perf_data[0].get("notes", "必要字段不足") if perf_data else "未知") + "\n")

    # A/B comparison
    lines.append("## 5. A/B 实验观察性比较\n")
    if ab_data and ab_data[0].get("experiment_group") != "not_applicable":
        lines.append("| 实验组 | 对照组 | 指标 | 组值 | 参考值 | 绝对差异 | 相对差异 | 样本量 | 统计检验 | 证据状态 | 因果结论 |")
        lines.append("|--------|--------|------|------|--------|----------|----------|--------|----------|----------|----------|")
        for a in ab_data:
            gv = format(a['group_value'], '.4f') if isinstance(a['group_value'], (int, float)) else "-"
            rv = format(a['reference_value'], '.4f') if isinstance(a['reference_value'], (int, float)) else "-"
            ad = format(a['absolute_difference'], '.4f') if isinstance(a['absolute_difference'], (int, float)) else "-"
            rd = format(a['relative_difference'], '.4f') if isinstance(a['relative_difference'], (int, float)) else "-"
            lines.append(f"| {a['experiment_group']} | {a['reference_group']} | {a['metric']} | {gv} | {rv} | {ad} | {rd} | {a['sample_size']} | {a['statistical_test_status']} | {a['evidence_status']} | {a['causal_conclusion']} |")
        lines.append("")
        lines.append("*注：以上为观察性比较，v1.3.0默认不执行统计显著性检验；观察差异不代表因果效应。*\n")
    else:
        lines.append("A/B 比较不可用：" + (ab_data[0].get("notes", "缺少实验组字段") if ab_data else "未知") + "\n")

    # Session-level amount checks
    lines.append("## 6. 金额质量检查\n")
    pm_col = field_map.get("payment_success")
    oa_col = field_map.get("order_amount")
    cv_col = field_map.get("conversion_value")
    ac_col = field_map.get("ad_cost")

    if grain == "session_event" and not pm_col:
        lines.append("**支付状态字段不可用**：数据中未映射到 payment_success/是否支付 等支付状态字段，无法确认支付成功会话。")
        lines.append("")
        lines.append("因此，以下指标无法计算：")
        lines.append("- 支付成功会话数 (paid_sessions)")
        lines.append("- 支付成功订单金额 (paid_order_amount)")
        lines.append("- 支付成功转化价值 (conversion_value)")
        lines.append("- 观察 ROAS 候选 (observed_roas_candidate)")
        lines.append("- 支付转化率")
        lines.append("")
        lines.append("广告成本仅作为成本候选保留，不构成支付成功 ROI 证据。\n")
    elif grain == "session_event" and pm_col and oa_col:
        pm_parsed, _ = _parse_payment_status(df[pm_col], field_type="payment")
        paid_mask = pm_parsed == True
        unpaid_mask = pm_parsed == False

        # Paid negative amounts
        neg_paid = df.loc[paid_mask & (pd.to_numeric(df[oa_col], errors="coerce") < 0)]
        if len(neg_paid) > 0:
            lines.append("### 已支付负订单金额异常\n")
            for idx in neg_paid.index:
                row_num = int(idx) + 2
                val = df.loc[idx, oa_col]
                lines.append(f"- 第{row_num}行: 订单金额={val}（已支付但金额为负，已保留在支付金额中）")
            lines.append("")

        # Unpaid positive amounts
        pos_unpaid = df.loc[unpaid_mask & (pd.to_numeric(df[oa_col], errors="coerce") > 0)]
        if len(pos_unpaid) > 0:
            lines.append("### 未支付正订单金额告警\n")
            for idx in pos_unpaid.index:
                row_num = int(idx) + 2
                val = df.loc[idx, oa_col]
                lines.append(f"- 第{row_num}行: 订单金额={val}（未支付但金额为正，形成口径一致性异常）")
            lines.append("")

        # Conversion value vs order_amount difference
        if cv_col:
            total_oa = float(pd.to_numeric(df[oa_col], errors="coerce").sum())
            total_cv = float(pd.to_numeric(df[cv_col], errors="coerce").sum())
            if abs(total_oa - total_cv) > 0.01:
                lines.append("### 转化价值与订单金额差异\n")
                lines.append(f"- 订单金额合计: {total_oa}")
                lines.append(f"- 转化价值合计: {total_cv}")
                lines.append(f"- 差异: {total_cv - total_oa}")
                lines.append("- conversion_value不能静默替代收入；其定义和订单金额差异需业务确认。\n")

    # Ad cost note
    if ac_col:
        total_ac = float(pd.to_numeric(df[ac_col], errors="coerce").sum())
        lines.append(f"### 广告成本\n")
        lines.append(f"- 广告成本合计: {total_ac}")
        lines.append("- 广告成本按行求和依赖行级成本可累加的业务口径，需业务确认。\n")

    # Data limitations
    lines.append("## 7. 数据限制与待业务确认项\n")
    lines.append("### 数据事实\n")
    lines.append("- 所有指标基于原始字段和明确公式直接计算。")
    lines.append("- 营销字段映射结果见 marketing_field_mapping.csv。")
    lines.append("")
    # v1.3.3: Document missing payment status
    pm_col = field_map.get("payment_success")
    if grain == "session_event" and not pm_col:
        lines.append("### 支付状态缺失\n")
        lines.append("- 数据中未映射到支付状态字段（payment_success/是否支付），无法确认支付成功会话。")
        lines.append("- 因此，所有支付成功口径指标（支付会话数、支付金额、支付转化价值、ROAS）均不可用。")
        lines.append("- 广告成本仅作为成本候选保留，不构成支付成功 ROI 证据。")
        lines.append("")
    lines.append("### 观察性差异\n")
    lines.append("- 组间差异为样本内观察值，不代表统计显著性。")
    lines.append("- 未执行统计显著性检验（v1.3.0默认不执行）。")
    lines.append("- 观察差异不代表因果效应。")
    lines.append("")
    lines.append("### 口径假设\n")
    lines.append("- observed_roas_candidate = 转化价值 / 广告成本，不代表增量、因果归因或已确认ROI。")
    lines.append("- 广告成本按行求和依赖行级成本可累加的业务口径。")
    lines.append("- 支付成功会话的订单金额口径，非真实订单量。")
    lines.append("")
    lines.append("### 待业务确认项\n")
    lines.append("- 广告成本口径：是否包含所有营销相关支出？")
    lines.append("- 转化价值定义：与订单金额的关系和差异。")
    lines.append("- 渠道归因规则：多触点归因方式。")
    lines.append("- 实验组分配机制：是否随机？")
    lines.append("- 漏斗阶段定义：各阶段的具体业务含义。")
    lines.append("")

    # Product list
    lines.append("## 8. 产物清单\n")
    lines.append("| 文件 | 说明 |")
    lines.append("|------|------|")
    lines.append("| marketing_field_mapping.csv | 营销字段映射 |")
    lines.append("| marketing_funnel_metrics.csv | 营销漏斗指标 |")
    lines.append("| marketing_campaign_performance.csv | 活动/渠道表现 |")
    lines.append("| marketing_ab_comparison.csv | A/B实验观察性比较 |")
    lines.append("| marketing_analysis_report.md | 营销结构化分析报告（本文件） |")
    lines.append("")

    report = "\n".join(lines)
    path = os.path.join(output_dir, "marketing_analysis_report.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(report)
    return path



def _write_run_metadata(source_file, df, start_time_str, end_time_str, elapsed_seconds,
                         output_files, is_full_scan, mode, submode=None,
                         marketing_data_grain=None, time_series_info=None):
    """Write run_metadata.json. Updated for v1.2.5 with SHA-256.
    
    v1.3.1: Added marketing_data_grain parameter for marketing analyst runs.
    """
    metadata = OrderedDict()
    metadata["skill_version"] = SKILL_VERSION
    metadata["upgrade_id"] = UPGRADE_ID
    metadata["mode"] = mode
    if submode:
        metadata["submode"] = submode
    if marketing_data_grain:
        metadata["marketing_data_grain"] = marketing_data_grain
    if time_series_info is not None:
        metadata["time_series_info"] = time_series_info
    metadata["source_file"] = source_file
    metadata["source_file_size_bytes"] = os.path.getsize(source_file) if os.path.exists(source_file) else 0
    # v1.2.5: source file SHA-256
    sha256_hash = ""
    if os.path.exists(source_file):
        try:
            with open(source_file, "rb") as f:
                sha256_hash = hashlib.sha256(f.read()).hexdigest()
        except Exception:
            sha256_hash = ""
    metadata["source_file_sha256"] = sha256_hash
    metadata["rows"] = len(df)
    metadata["columns"] = len(df.columns)
    metadata["start_time"] = start_time_str
    metadata["end_time"] = end_time_str
    metadata["elapsed_seconds"] = round(elapsed_seconds, 2)
    metadata["is_full_scan"] = is_full_scan
    metadata["generated_files"] = sorted(output_files)
    return metadata


# ============================================================
# v1.4.0 - Modeling Data Mining Mode (Binary Classification)
# ============================================================

# Leakage indicator keywords: fields whose names suggest they are only
# available AFTER the outcome is known.
_LEAKAGE_KEYWORDS = [
    "after", "post", "future", "result", "outcome", "resolution",
    "后", "之后", "结果后", "流失后", "取消后", "售后", "解决",
]


def _is_id_column(col):
    """Check if a column name suggests it is a unique identifier."""
    col_lower = col.strip().lower().replace(" ", "_").replace("\u3000", "_")
    id_indicators = ["id", "key", "uuid", "hash", "token", "编号"]
    return any(ind in col_lower for ind in id_indicators)


def _is_leakage_column(col):
    """Check if a column name suggests post-outcome leakage risk."""
    col_lower = col.strip().lower().replace(" ", "_").replace("\u3000", "_")
    return any(kw in col_lower for kw in _LEAKAGE_KEYWORDS)


def _build_modeling_field_mapping(df, target_field, exclude_cols=None, training_completed=False):
    """Build modeling field mapping CSV data.

    Returns list of dicts with columns:
      source_column, role, actually_used, exclusion_reason, leakage_risk, data_quality
    
    v1.4.1: Added training_completed parameter. When False, all feature columns
    have actually_used=no (honest degradation for not_applicable cases).
    """
    if exclude_cols is None:
        exclude_cols = set()
    mapping = []
    for col in df.columns:
        entry = {
            "source_column": col,
            "role": "feature",
            "actually_used": "yes" if training_completed else "no",
            "exclusion_reason": "",
            "leakage_risk": "none",
            "data_quality": "",
        }
        if col == target_field:
            entry["role"] = "target"
            entry["actually_used"] = "yes" if training_completed else "no"
            if training_completed:
                entry["exclusion_reason"] = "目标字段"
            else:
                entry["exclusion_reason"] = "仅用于校验，未进入模型训练"
            mapping.append(entry)
            continue
        if col in exclude_cols:
            entry["role"] = "excluded"
            entry["actually_used"] = "no"
            entry["exclusion_reason"] = exclude_cols[col]
            if _is_leakage_column(col):
                entry["leakage_risk"] = "high"
            mapping.append(entry)
            continue
        if _is_id_column(col):
            entry["role"] = "excluded"
            entry["actually_used"] = "no"
            entry["exclusion_reason"] = "唯一标识/高基数ID字段，不作为特征"
            mapping.append(entry)
            continue
        if _is_leakage_column(col):
            entry["role"] = "excluded"
            entry["actually_used"] = "no"
            entry["exclusion_reason"] = "潜在事后泄漏风险：字段名称暗示结果发生后才能获得"
            entry["leakage_risk"] = "high"
            mapping.append(entry)
            continue
        if not training_completed:
            entry["exclusion_reason"] = "候选特征，未实际进入模型训练"
        # Data quality notes
        null_count = int(df[col].isna().sum())
        if null_count > 0:
            entry["data_quality"] = f"缺失{null_count}条"
        mapping.append(entry)
    return mapping


def _write_modeling_field_mapping(mapping_data, output_dir):
    """Write modeling_field_mapping.csv."""
    path = os.path.join(output_dir, "modeling_field_mapping.csv")
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "source_column", "role", "actually_used", "exclusion_reason",
            "leakage_risk", "data_quality"
        ])
        writer.writeheader()
        for row in mapping_data:
            writer.writerow(row)
    return path


def _write_modeling_split_metadata(split_meta, output_dir):
    """Write modeling_split_metadata.json."""
    path = os.path.join(output_dir, "modeling_split_metadata.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(split_meta, f, ensure_ascii=False, indent=2)
    return path


def _write_model_metrics(metrics, output_dir):
    """Write model_metrics.json."""
    path = os.path.join(output_dir, "model_metrics.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)
    return path


def _write_feature_importance(importance_data, output_dir):
    """Write feature_importance.csv."""
    path = os.path.join(output_dir, "feature_importance.csv")
    with open(path, "w", encoding="utf-8", newline="") as f:
        if importance_data:
            writer = csv.DictWriter(f, fieldnames=list(importance_data[0].keys()))
            writer.writeheader()
            for row in importance_data:
                writer.writerow(row)
        else:
            # Write header-only with note
            f.write("feature,importance,coefficient,record_type,source_column,feature_level,aggregation_method,notes\n")
            f.write("not_applicable,not_applicable,not_applicable,not_applicable,not_applicable,not_applicable,not_applicable,无法计算特征重要性\n")
    return path


def _write_modeling_analysis_report(report_text, output_dir):
    """Write modeling_analysis_report.md."""
    path = os.path.join(output_dir, "modeling_analysis_report.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(report_text)
    return path


def _write_modeling_run_metadata(meta, output_dir):
    """Write modeling_run_metadata.json."""
    path = os.path.join(output_dir, "modeling_run_metadata.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return path


# --- v1.5.0 (UP-009): OOF validation functions ---

def _write_model_validation_metrics(metrics, output_dir):
    """Write model_validation_metrics.json."""
    path = os.path.join(output_dir, "model_validation_metrics.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)
    return path


def _write_model_validation_fold_metrics(fold_rows, output_dir, reason=""):
    """Write model_validation_fold_metrics.csv."""
    path = os.path.join(output_dir, "model_validation_fold_metrics.csv")
    with open(path, "w", encoding="utf-8", newline="") as f:
        if not fold_rows:
            f.write("fold_id,status,train_samples,validation_samples,train_class_distribution,"
                    "validation_class_distribution,model_accuracy,model_precision,model_recall,"
                    "model_f1,model_roc_auc,roc_auc_reason,preprocessing_fit_scope,"
                    "random_seed,notes\n")
            notes_escaped = reason.replace('"', '""')
            f.write(f",not_applicable,,,,,,,,,,,,,\"{notes_escaped}\"\n")
        else:
            writer = csv.DictWriter(f, fieldnames=list(fold_rows[0].keys()))
            writer.writeheader()
            for row in fold_rows:
                writer.writerow(row)
    return path


def _write_model_oof_predictions(pred_rows, output_dir, reason=""):
    """Write model_oof_predictions.csv."""
    path = os.path.join(output_dir, "model_oof_predictions.csv")
    with open(path, "w", encoding="utf-8", newline="") as f:
        if not pred_rows:
            f.write("source_row_index,identifier_column,record_identifier,actual_label,"
                    "predicted_label,positive_class_label,probability_of_positive_class,"
                    "fold_id,prediction_scope,status,notes\n")
            notes_escaped = reason.replace('"', '""')
            f.write(f",,,,,,,,,not_applicable,\"{notes_escaped}\"\n")
        else:
            writer = csv.DictWriter(f, fieldnames=list(pred_rows[0].keys()))
            writer.writeheader()
            for row in pred_rows:
                writer.writerow(row)
    return path


def _run_oof_validation(df, target_field, output_dir, excluded_fields, feature_cols,
                        numeric_feature_cols, categorical_feature_cols, unique_labels,
                        positive_class_label, file_path, start_time, start_time_str,
                        X_train_raw, y_train, X_test_raw, y_test, train_indices, test_indices):
    """Run StratifiedKFold OOF validation within the holdout training partition only.

    Returns (validation_metrics, fold_rows, oof_pred_rows, oof_files).
    All values populated even when OOF is not applicable.
    """
    oof_files = []
    holdout_training_samples = len(y_train)
    holdout_test_samples = len(y_test)

    # Count minority class in training partition
    train_class_dist = {}
    for k in unique_labels:
        train_class_dist[str(k)] = int((y_train == k).sum())
    minority_train_count = min(train_class_dist.values())

    # Determine if OOF is applicable
    if minority_train_count < 3:
        reason = (f"留出集训练分区中少数类样本数={minority_train_count}，"
                  f"低于最低要求3，无法执行分层折外验证")
        na_metrics = {
            "modeling_status": "completed",
            "validation_status": "not_applicable",
            "validation_method": "not_applicable",
            "validation_input_scope": "holdout_training_partition_only",
            "random_seed": 42,
            "n_splits_requested": 5,
            "n_splits_used": 0,
            "holdout_training_samples": holdout_training_samples,
            "holdout_test_samples": holdout_test_samples,
            "cv_eligible_samples": 0,
            "class_distribution": {},
            "positive_class_label": positive_class_label,
            "classification_threshold": 0.5,
            "threshold_source": "default_fixed_0.5",
            "prediction_scope": "not_applicable",
            "model_algorithm": "LogisticRegression",
            "oof_accuracy": None,
            "oof_precision": None,
            "oof_recall": None,
            "oof_f1": None,
            "oof_roc_auc": None,
            "oof_roc_auc_reason": "",
            "preprocessing_fit_scope": "fold_training_only",
            "not_applicable_reason": reason,
        }
        _write_model_validation_metrics(na_metrics, output_dir)
        oof_files.append(os.path.join(output_dir, "model_validation_metrics.json"))

        # Fold CSV: not_applicable placeholder
        _write_model_validation_fold_metrics([], output_dir, reason)
        oof_files.append(os.path.join(output_dir, "model_validation_fold_metrics.csv"))

        # OOF predictions: not_applicable placeholder
        _write_model_oof_predictions([], output_dir, reason)
        oof_files.append(os.path.join(output_dir, "model_oof_predictions.csv"))

        return na_metrics, [], [], oof_files

    # Determine number of folds
    n_splits_used = min(5, minority_train_count)
    if n_splits_used < 3:
        n_splits_used = 3

    from sklearn.model_selection import StratifiedKFold
    skf = StratifiedKFold(n_splits=n_splits_used, shuffle=True, random_state=42)

    fold_rows = []
    oof_pred_rows = []
    all_oof_actuals = []
    all_oof_probs = []
    all_oof_preds = []

    # Find identifier column for OOF predictions
    identifier_col = None
    for col in df.columns:
        if col in excluded_fields:
            col_lower = col.strip().lower().replace(" ", "_").replace("\u3000", "_")
            if any(ind in col_lower for ind in ["id", "key", "uuid", "hash", "token", "编号"]):
                identifier_col = col
                break

    fold_id = 0
    for train_idx, val_idx in skf.split(X_train_raw, y_train):
        fold_id += 1

        # Get fold training and validation data from the training partition
        X_fold_train_raw = X_train_raw.iloc[train_idx]
        y_fold_train = y_train[train_idx]
        X_fold_val_raw = X_train_raw.iloc[val_idx]
        y_fold_val = y_train[val_idx]

        # Fit preprocessing on fold training records only
        X_fold_train_list = []
        X_fold_val_list = []

        for col in numeric_feature_cols:
            train_vals = pd.to_numeric(X_fold_train_raw[col], errors="coerce")
            median_val = train_vals.median() if train_vals.notna().sum() > 0 else 0
            train_filled = train_vals.fillna(median_val)
            val_vals = pd.to_numeric(X_fold_val_raw[col], errors="coerce").fillna(median_val)
            scaler = StandardScaler()
            train_scaled = scaler.fit_transform(train_filled.values.reshape(-1, 1))
            val_scaled = scaler.transform(val_vals.values.reshape(-1, 1))
            X_fold_train_list.append(train_scaled)
            X_fold_val_list.append(val_scaled)

        for col in categorical_feature_cols:
            from sklearn.preprocessing import OneHotEncoder
            train_col = X_fold_train_raw[col].astype(str).fillna("missing")
            val_col = X_fold_val_raw[col].astype(str).fillna("missing")
            ohe = OneHotEncoder(handle_unknown='ignore', sparse_output=False)
            train_encoded = ohe.fit_transform(train_col.values.reshape(-1, 1))
            val_encoded = ohe.transform(val_col.values.reshape(-1, 1))
            X_fold_train_list.append(train_encoded)
            X_fold_val_list.append(val_encoded)

        X_fold_train = np.column_stack(X_fold_train_list)
        X_fold_val = np.column_stack(X_fold_val_list)

        # Train model on fold training data
        fold_model = LogisticRegression(random_state=42, max_iter=1000, solver="lbfgs")
        fold_model.fit(X_fold_train, y_fold_train)

        # Predict on fold validation data
        val_probs = fold_model.predict_proba(X_fold_val)[:, 1]
        val_preds = (val_probs >= 0.5).astype(int)

        # Compute fold metrics
        fold_accuracy = float(accuracy_score(y_fold_val, val_preds))
        fold_precision = float(precision_score(y_fold_val, val_preds, zero_division=0))
        fold_recall = float(recall_score(y_fold_val, val_preds, zero_division=0))
        fold_f1 = float(f1_score(y_fold_val, val_preds, zero_division=0))

        fold_roc_auc = None
        roc_auc_reason = ""
        if len(np.unique(y_fold_val)) == 2:
            try:
                fold_roc_auc = float(roc_auc_score(y_fold_val, val_probs))
            except Exception:
                fold_roc_auc = None
                roc_auc_reason = "ROC-AUC 计算失败"
        else:
            roc_auc_reason = "验证集中仅存在一个类别，无法计算 ROC-AUC"

        # Class distributions for this fold
        fold_train_class_dist = {}
        fold_val_class_dist = {}
        for k in unique_labels:
            fold_train_class_dist[str(k)] = int((y_fold_train == k).sum())
            fold_val_class_dist[str(k)] = int((y_fold_val == k).sum())

        fold_row = {
            "fold_id": fold_id,
            "status": "completed",
            "train_samples": len(y_fold_train),
            "validation_samples": len(y_fold_val),
            "train_class_distribution": json.dumps(fold_train_class_dist, ensure_ascii=False),
            "validation_class_distribution": json.dumps(fold_val_class_dist, ensure_ascii=False),
            "model_accuracy": fold_accuracy,
            "model_precision": fold_precision,
            "model_recall": fold_recall,
            "model_f1": fold_f1,
            "model_roc_auc": fold_roc_auc,
            "roc_auc_reason": roc_auc_reason,
            "preprocessing_fit_scope": "fold_training_only",
            "random_seed": 42,
            "notes": "",
        }
        fold_rows.append(fold_row)

        # Build OOF predictions for this fold's validation samples
        # Map back to original DataFrame indices
        original_val_indices = X_train_raw.index[val_idx]
        for j, orig_idx in enumerate(original_val_indices):
            actual = int(y_fold_val[j])
            pred = int(val_preds[j])
            prob = float(val_probs[j])
            prob = max(0.0, min(1.0, prob))

            # Get identifier value if available
            ident_val = ""
            if identifier_col and identifier_col in df.columns:
                ident_val = str(df.loc[orig_idx, identifier_col])

            pred_row = {
                "source_row_index": int(orig_idx),
                "identifier_column": identifier_col if identifier_col else "",
                "record_identifier": ident_val,
                "actual_label": actual,
                "predicted_label": pred,
                "positive_class_label": positive_class_label,
                "probability_of_positive_class": prob,
                "fold_id": fold_id,
                "prediction_scope": "validation_only_out_of_fold",
                "status": "completed",
                "notes": "",
            }
            oof_pred_rows.append(pred_row)

        all_oof_actuals.extend(y_fold_val.tolist())
        all_oof_probs.extend(val_probs.tolist())
        all_oof_preds.extend(val_preds.tolist())

    # Compute aggregate OOF metrics
    oof_accuracy = float(accuracy_score(all_oof_actuals, all_oof_preds))
    oof_precision = float(precision_score(all_oof_actuals, all_oof_preds, zero_division=0))
    oof_recall = float(recall_score(all_oof_actuals, all_oof_preds, zero_division=0))
    oof_f1 = float(f1_score(all_oof_actuals, all_oof_preds, zero_division=0))

    oof_roc_auc = None
    oof_roc_auc_reason = ""
    if len(np.unique(all_oof_actuals)) == 2:
        try:
            oof_roc_auc = float(roc_auc_score(all_oof_actuals, all_oof_probs))
        except Exception:
            oof_roc_auc = None
            oof_roc_auc_reason = "ROC-AUC 计算失败"
    else:
        oof_roc_auc_reason = "OOF 预测中仅存在一个类别，无法计算 ROC-AUC"

    # OOF class distribution
    oof_class_dist = {}
    for k in unique_labels:
        oof_class_dist[str(k)] = all_oof_actuals.count(k)

    validation_metrics = {
        "modeling_status": "completed",
        "validation_status": "completed",
        "validation_method": "StratifiedKFold_out_of_fold",
        "validation_input_scope": "holdout_training_partition_only",
        "random_seed": 42,
        "n_splits_requested": 5,
        "n_splits_used": n_splits_used,
        "holdout_training_samples": holdout_training_samples,
        "holdout_test_samples": holdout_test_samples,
        "cv_eligible_samples": len(oof_pred_rows),
        "class_distribution": oof_class_dist,
        "positive_class_label": positive_class_label,
        "classification_threshold": 0.5,
        "threshold_source": "default_fixed_0.5",
        "prediction_scope": "validation_only_out_of_fold",
        "model_algorithm": "LogisticRegression",
        "oof_accuracy": oof_accuracy,
        "oof_precision": oof_precision,
        "oof_recall": oof_recall,
        "oof_f1": oof_f1,
        "oof_roc_auc": oof_roc_auc,
        "oof_roc_auc_reason": oof_roc_auc_reason,
        "preprocessing_fit_scope": "fold_training_only",
        "not_applicable_reason": "",
    }
    _write_model_validation_metrics(validation_metrics, output_dir)
    oof_files.append(os.path.join(output_dir, "model_validation_metrics.json"))

    _write_model_validation_fold_metrics(fold_rows, output_dir)
    oof_files.append(os.path.join(output_dir, "model_validation_fold_metrics.csv"))

    _write_model_oof_predictions(oof_pred_rows, output_dir)
    oof_files.append(os.path.join(output_dir, "model_oof_predictions.csv"))

    return validation_metrics, fold_rows, oof_pred_rows, oof_files


def _build_oof_report_section(validation_metrics, fold_rows, metrics):
    """Build the OOF validation section for the modeling analysis report."""
    lines = []
    lines.append("")
    lines.append("## 折外验证与预测审阅\n")
    lines.append("**说明**: 以下结果为留出集训练分区内的分层折外（OOF）验证，用于离线稳定性评估与误判审阅。")
    lines.append("OOF 记录由未用该记录训练的折内模型给出，不代表线上效果、业务收益、因果效应或自动行动建议。\n")

    val_status = validation_metrics.get("validation_status", "not_applicable")
    if val_status == "not_applicable":
        reason = validation_metrics.get("not_applicable_reason", "未指定原因")
        lines.append(f"**状态**: 折外验证不适用\n")
        lines.append(f"**原因**: {reason}\n")
        lines.append("基础留出集评估状态：completed\n")
        lines.append("OOF 未完成，以下为留出测试集指标（与上方第4节相同）：\n")
        lines.append(f"- 留出测试集 Accuracy: {metrics.get('model_accuracy', 'N/A')}")
        lines.append(f"- 留出测试集 Precision: {metrics.get('model_precision', 'N/A')}")
        lines.append(f"- 留出测试集 Recall: {metrics.get('model_recall', 'N/A')}")
        lines.append(f"- 留出测试集 F1: {metrics.get('model_f1', 'N/A')}")
        if metrics.get('model_roc_auc') is not None:
            lines.append(f"- 留出测试集 ROC-AUC: {metrics['model_roc_auc']:.4f}")
        lines.append("")
        return "\n".join(lines)

    n_splits = validation_metrics.get("n_splits_used", 0)
    lines.append("### 数据范围\n")
    lines.append(f"- 验证输入范围: {validation_metrics.get('validation_input_scope', 'N/A')}")
    lines.append(f"- 留出集训练样本数: {validation_metrics.get('holdout_training_samples', 'N/A')}")
    lines.append(f"- 留出集测试样本数: {validation_metrics.get('holdout_test_samples', 'N/A')}")
    lines.append(f"- OOF 参与样本数: {validation_metrics.get('cv_eligible_samples', 'N/A')}")
    lines.append(f"- OOF 类别分布: {validation_metrics.get('class_distribution', {})}")
    lines.append("")

    lines.append("### 验证方法\n")
    lines.append(f"- 方法: {validation_metrics.get('validation_method', 'N/A')}")
    lines.append(f"- 请求折数: {validation_metrics.get('n_splits_requested', 'N/A')}")
    lines.append(f"- 实际折数: {n_splits}")
    lines.append(f"- 随机种子: {validation_metrics.get('random_seed', 'N/A')}")
    lines.append(f"- 分类阈值: {validation_metrics.get('classification_threshold', 'N/A')}（固定，未调优）")
    lines.append(f"- 预处理拟合范围: {validation_metrics.get('preprocessing_fit_scope', 'N/A')}")
    lines.append("")

    if n_splits < 5:
        lines.append(f"**注意**: 实际折数 ({n_splits}) 少于请求折数 (5)，因为训练分区少数类样本有限，稳定性可能受限。\n")

    lines.append("### OOF 汇总指标\n")
    lines.append("| 指标 | 留出测试集 | OOF 汇总 |")
    lines.append("|------|-----------|----------|")
    oof_acc = validation_metrics.get("oof_accuracy")
    oof_prec = validation_metrics.get("oof_precision")
    oof_rec = validation_metrics.get("oof_recall")
    oof_f1 = validation_metrics.get("oof_f1")
    oof_auc = validation_metrics.get("oof_roc_auc")

    test_acc = metrics.get("model_accuracy")
    test_prec = metrics.get("model_precision")
    test_rec = metrics.get("model_recall")
    test_f1 = metrics.get("model_f1")
    test_auc = metrics.get("model_roc_auc")

    lines.append(f"| Accuracy | {test_acc if test_acc is None else f'{test_acc:.4f}'} | {oof_acc if oof_acc is None else f'{oof_acc:.4f}'} |")
    lines.append(f"| Precision | {test_prec if test_prec is None else f'{test_prec:.4f}'} | {oof_prec if oof_prec is None else f'{oof_prec:.4f}'} |")
    lines.append(f"| Recall | {test_rec if test_rec is None else f'{test_rec:.4f}'} | {oof_rec if oof_rec is None else f'{oof_rec:.4f}'} |")
    lines.append(f"| F1 | {test_f1 if test_f1 is None else f'{test_f1:.4f}'} | {oof_f1 if oof_f1 is None else f'{oof_f1:.4f}'} |")
    lines.append(f"| ROC-AUC | {test_auc if test_auc is None else f'{test_auc:.4f}'} | {oof_auc if oof_auc is None else f'{oof_auc:.4f}'} |")
    lines.append("")

    lines.append("**说明**: 留出测试集指标和 OOF 汇总指标基于不同的数据分区计算，不能直接比较或合并。")
    lines.append("两者都是同一模型配置下的评估结果，但 OOF 汇总利用了训练分区内所有样本的预测。\n")

    lines.append("### 每折指标\n")
    lines.append("| 折号 | 训练样本 | 验证样本 | Accuracy | Precision | Recall | F1 | ROC-AUC |")
    lines.append("|------|----------|----------|----------|-----------|--------|-----|---------|")
    for fr in fold_rows:
        fa = fr.get("model_accuracy")
        fp = fr.get("model_precision")
        fr_ = fr.get("model_recall")
        ff = fr.get("model_f1")
        fau = fr.get("model_roc_auc")
        lines.append(
            f"| {fr['fold_id']} | {fr['train_samples']} | {fr['validation_samples']} | "
            f"{fa if fa is None else f'{fa:.4f}'} | {fp if fp is None else f'{fp:.4f}'} | "
            f"{fr_ if fr_ is None else f'{fr_:.4f}'} | {ff if ff is None else f'{ff:.4f}'} | "
            f"{fau if fau is None else f'{fau:.4f}'} |"
        )
    lines.append("")

    lines.append("### 限制与注意事项\n")
    lines.append("- OOF 结果为离线验证/预测审阅用折外预测，不是线上预测、生产评分、行动名单、客户处置建议或自动化决策。")
    lines.append("- 分类阈值固定为 0.5，未根据 OOF 或留出测试集指标调优。")
    lines.append("- 每折预处理仅在折内训练记录拟合，无数据泄漏。")
    lines.append("- 特征重要性及其非因果边界保持不变（见第5节）。")
    lines.append("- OOF 指标与留出测试集指标不可混合或合并为单一评估分数。")
    lines.append("")

    return "\n".join(lines)


def _write_oof_placeholder_files(output_dir, modeling_files, reason=""):
    """Write OOF placeholder files for not_applicable cases and add to modeling_files list."""
    na_val_metrics = {
        "modeling_status": "not_applicable",
        "validation_status": "not_applicable",
        "validation_method": "not_applicable",
        "validation_input_scope": "not_applicable",
        "random_seed": 42,
        "n_splits_requested": 5,
        "n_splits_used": 0,
        "holdout_training_samples": 0,
        "holdout_test_samples": 0,
        "cv_eligible_samples": 0,
        "class_distribution": {},
        "positive_class_label": "",
        "classification_threshold": 0.5,
        "threshold_source": "default_fixed_0.5",
        "prediction_scope": "not_applicable",
        "model_algorithm": "LogisticRegression",
        "oof_accuracy": None,
        "oof_precision": None,
        "oof_recall": None,
        "oof_f1": None,
        "oof_roc_auc": None,
        "oof_roc_auc_reason": "",
        "preprocessing_fit_scope": "fold_training_only",
        "not_applicable_reason": reason,
    }
    _write_model_validation_metrics(na_val_metrics, output_dir)
    p = os.path.join(output_dir, "model_validation_metrics.json")
    if p not in modeling_files:
        modeling_files.append(p)

    _write_model_validation_fold_metrics([], output_dir, reason)
    p = os.path.join(output_dir, "model_validation_fold_metrics.csv")
    if p not in modeling_files:
        modeling_files.append(p)

    _write_model_oof_predictions([], output_dir, reason)
    p = os.path.join(output_dir, "model_oof_predictions.csv")
    if p not in modeling_files:
        modeling_files.append(p)


def _run_binary_classification(df, target_field, output_dir, file_path, start_time, start_time_str):
    """Run binary classification modeling pipeline.

    Args:
        start_time: float Unix timestamp from time.time() in summarize_csv().
                     Used as the single timing base for all elapsed_seconds calculations.
        start_time_str: human-readable start time string for metadata display.

    Returns (modeling_files, split_meta, metrics, importance_data, report_text, run_meta).
    All values are populated even on failure (not_applicable status).
    """
    modeling_files = []
    end_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Default preflight for early-exit cases (preflight not yet run)
    _NOT_RUN_PREFLIGHT = {
        "status": "not_run",
        "scikit_learn_required": ">=1.2,<2.0",
        "scikit_learn_version": None,
        "python_version": _sys.version.split()[0],
        "import_check": "not_run",
        "version_check": "not_run",
        "onehot_api_check": "not_run",
        "logistic_regression_api_check": "not_run",
        "failure_reason": "",
    }

    # --- Step 1: Validate target field ---
    if target_field not in df.columns:
        reason = f"目标字段 '{target_field}' 在数据中不存在"
        na_mapping = _build_modeling_field_mapping(df, target_field, training_completed=False)
        na_mapping.append({
            "source_column": target_field,
            "role": "target",
            "actually_used": "no",
            "exclusion_reason": reason,
            "leakage_risk": "none",
            "data_quality": "字段不存在"
        })
        p = _write_modeling_field_mapping(na_mapping, output_dir)
        if p:
            modeling_files.append(p)

        split_meta = {
            "task_type": "binary_classification",
            "target_field": target_field,
            "random_seed": 42,
            "split_method": "not_applicable",
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "train_samples": 0,
            "test_samples": 0,
            "class_distribution_before_split": {},
            "class_distribution_train": {},
            "class_distribution_test": {},
            "actual_feature_count": 0,
            "excluded_fields": [target_field],
            "dependency_preflight": _NOT_RUN_PREFLIGHT,
        }
        _write_modeling_split_metadata(split_meta, output_dir)
        modeling_files.append(os.path.join(output_dir, "modeling_split_metadata.json"))

        metrics = {
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "baseline_algorithm": "not_applicable",
            "baseline_accuracy": None,
            "baseline_precision": None,
            "baseline_recall": None,
            "baseline_f1": None,
            "baseline_roc_auc": None,
            "model_algorithm": "not_applicable",
            "model_parameters": {},
            "model_accuracy": None,
            "model_precision": None,
            "model_recall": None,
            "model_f1": None,
            "model_roc_auc": None,
            "test_set_size": 0,
            "dependency_preflight": _NOT_RUN_PREFLIGHT,
        }
        _write_model_metrics(metrics, output_dir)
        modeling_files.append(os.path.join(output_dir, "model_metrics.json"))

        _write_feature_importance([], output_dir)
        modeling_files.append(os.path.join(output_dir, "feature_importance.csv"))

        report = _build_modeling_report_na(reason, target_field, df, split_meta, metrics)
        _write_modeling_analysis_report(report, output_dir)
        modeling_files.append(os.path.join(output_dir, "modeling_analysis_report.md"))

        # v1.5.0: Write OOF placeholder files for not_applicable case
        _write_oof_placeholder_files(output_dir, modeling_files, reason)

        # v1.4.7: Add modeling_run_metadata.json to generated_files before writing
        modeling_files.append(os.path.join(output_dir, "modeling_run_metadata.json"))
        run_meta = {
            "skill_version": SKILL_VERSION,
            "upgrade_id": UPGRADE_ID,
            "mode": "modeling_data_mining",
            "source_file": file_path,
            "source_file_sha256": _compute_file_sha256(file_path),
            "target_field": target_field,
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "start_time": start_time_str,
            "end_time": end_time_str,
            "elapsed_seconds": max(0.0, round(time.time() - start_time, 2)),
            "generated_files": modeling_files,
            "dependency_preflight": _NOT_RUN_PREFLIGHT,
        }
        _write_modeling_run_metadata(run_meta, output_dir)

        return modeling_files, split_meta, metrics, [], report, run_meta

    # --- Step 2: Parse target labels ---
    target_raw = df[target_field]
    target_parsed = pd.to_numeric(target_raw, errors="coerce")
    valid_target = target_parsed.dropna()
    unique_labels = sorted(valid_target.unique())

    if len(unique_labels) != 2:
        reason = f"目标字段 '{target_field}' 的有效标签数={len(unique_labels)}，不是二分类（需要恰好2类）"
        # Build mapping with target
        mapping = _build_modeling_field_mapping(df, target_field, training_completed=False)
        p = _write_modeling_field_mapping(mapping, output_dir)
        if p:
            modeling_files.append(p)

        split_meta = {
            "task_type": "binary_classification",
            "target_field": target_field,
            "random_seed": 42,
            "split_method": "not_applicable",
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "train_samples": 0,
            "test_samples": 0,
            "class_distribution_before_split": {str(k): int((valid_target == k).sum()) for k in unique_labels},
            "class_distribution_train": {},
            "class_distribution_test": {},
            "actual_feature_count": 0,
            "excluded_fields": [],
            "dependency_preflight": _NOT_RUN_PREFLIGHT,
        }
        _write_modeling_split_metadata(split_meta, output_dir)
        modeling_files.append(os.path.join(output_dir, "modeling_split_metadata.json"))

        metrics = {
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "baseline_algorithm": "not_applicable",
            "baseline_accuracy": None,
            "baseline_precision": None,
            "baseline_recall": None,
            "baseline_f1": None,
            "baseline_roc_auc": None,
            "model_algorithm": "not_applicable",
            "model_parameters": {},
            "model_accuracy": None,
            "model_precision": None,
            "model_recall": None,
            "model_f1": None,
            "model_roc_auc": None,
            "test_set_size": 0,
            "dependency_preflight": _NOT_RUN_PREFLIGHT,
        }
        _write_model_metrics(metrics, output_dir)
        modeling_files.append(os.path.join(output_dir, "model_metrics.json"))

        _write_feature_importance([], output_dir)
        modeling_files.append(os.path.join(output_dir, "feature_importance.csv"))

        report = _build_modeling_report_na(reason, target_field, df, split_meta, metrics)
        _write_modeling_analysis_report(report, output_dir)
        modeling_files.append(os.path.join(output_dir, "modeling_analysis_report.md"))

        # v1.5.0: Write OOF placeholder files for not_applicable case
        _write_oof_placeholder_files(output_dir, modeling_files, reason)

        # v1.4.7: Add modeling_run_metadata.json to generated_files before writing
        modeling_files.append(os.path.join(output_dir, "modeling_run_metadata.json"))
        run_meta = {
            "skill_version": SKILL_VERSION,
            "upgrade_id": UPGRADE_ID,
            "mode": "modeling_data_mining",
            "source_file": file_path,
            "source_file_sha256": _compute_file_sha256(file_path),
            "target_field": target_field,
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "start_time": start_time_str,
            "end_time": end_time_str,
            "elapsed_seconds": max(0.0, round(time.time() - start_time, 2)),
            "generated_files": modeling_files,
            "dependency_preflight": _NOT_RUN_PREFLIGHT,
        }
        _write_modeling_run_metadata(run_meta, output_dir)

        return modeling_files, split_meta, metrics, [], report, run_meta

    # --- Step 3: Dependency preflight (v1.4.3) ---
    dep_preflight = _dependency_preflight()
    if dep_preflight["status"] != "passed":
        reason = dep_preflight["failure_reason"]
        mapping = _build_modeling_field_mapping(df, target_field, training_completed=False)
        p = _write_modeling_field_mapping(mapping, output_dir)
        if p:
            modeling_files.append(p)

        split_meta = {
            "task_type": "binary_classification",
            "target_field": target_field,
            "random_seed": 42,
            "split_method": "not_applicable",
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "train_samples": 0,
            "test_samples": 0,
            "class_distribution_before_split": {str(k): int((valid_target == k).sum()) for k in unique_labels},
            "class_distribution_train": {},
            "class_distribution_test": {},
            "actual_feature_count": 0,
            "excluded_fields": [],
            "dependency_preflight": dep_preflight,
        }
        _write_modeling_split_metadata(split_meta, output_dir)
        modeling_files.append(os.path.join(output_dir, "modeling_split_metadata.json"))

        metrics = {
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "baseline_algorithm": "not_applicable",
            "baseline_accuracy": None,
            "baseline_precision": None,
            "baseline_recall": None,
            "baseline_f1": None,
            "baseline_roc_auc": None,
            "model_algorithm": "not_applicable",
            "model_parameters": {},
            "model_accuracy": None,
            "model_precision": None,
            "model_recall": None,
            "model_f1": None,
            "model_roc_auc": None,
            "test_set_size": 0,
            "dependency_preflight": dep_preflight,
        }
        _write_model_metrics(metrics, output_dir)
        modeling_files.append(os.path.join(output_dir, "model_metrics.json"))

        _write_feature_importance([], output_dir)
        modeling_files.append(os.path.join(output_dir, "feature_importance.csv"))

        report = _build_modeling_report_na(reason, target_field, df, split_meta, metrics, is_dependency_issue=True)
        _write_modeling_analysis_report(report, output_dir)
        modeling_files.append(os.path.join(output_dir, "modeling_analysis_report.md"))

        # v1.5.0: Write OOF placeholder files for not_applicable case
        _write_oof_placeholder_files(output_dir, modeling_files, reason)

        # v1.4.7: Add modeling_run_metadata.json to generated_files before writing
        modeling_files.append(os.path.join(output_dir, "modeling_run_metadata.json"))
        run_meta = {
            "skill_version": SKILL_VERSION,
            "upgrade_id": UPGRADE_ID,
            "mode": "modeling_data_mining",
            "source_file": file_path,
            "source_file_sha256": _compute_file_sha256(file_path),
            "target_field": target_field,
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "start_time": start_time_str,
            "end_time": end_time_str,
            "elapsed_seconds": max(0.0, round(time.time() - start_time, 2)),
            "generated_files": modeling_files,
            "dependency_preflight": dep_preflight,
        }
        _write_modeling_run_metadata(run_meta, output_dir)

        return modeling_files, split_meta, metrics, [], report, run_meta

    # --- Step 4: Build feature set (exclude target, IDs, leakage fields) ---
    excluded_fields = {}
    excluded_fields[target_field] = "目标字段"

    for col in df.columns:
        if col == target_field:
            continue
        if _is_id_column(col):
            excluded_fields[col] = "唯一标识/高基数ID字段，不作为特征"
        elif _is_leakage_column(col):
            excluded_fields[col] = "潜在事后泄漏风险：字段名称暗示结果发生后才能获得"

    feature_cols = [c for c in df.columns if c not in excluded_fields]

    if len(feature_cols) < 1:
        reason = "可用特征数为0，无法训练模型"
        mapping = _build_modeling_field_mapping(df, target_field, excluded_fields, training_completed=False)
        p = _write_modeling_field_mapping(mapping, output_dir)
        if p:
            modeling_files.append(p)

        split_meta = {
            "task_type": "binary_classification",
            "target_field": target_field,
            "random_seed": 42,
            "split_method": "not_applicable",
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "train_samples": 0,
            "test_samples": 0,
            "class_distribution_before_split": {str(k): int((valid_target == k).sum()) for k in unique_labels},
            "class_distribution_train": {},
            "class_distribution_test": {},
            "actual_feature_count": 0,
            "excluded_fields": list(excluded_fields.keys()),
            "dependency_preflight": dep_preflight,
        }
        _write_modeling_split_metadata(split_meta, output_dir)
        modeling_files.append(os.path.join(output_dir, "modeling_split_metadata.json"))

        metrics = {
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "baseline_algorithm": "not_applicable",
            "baseline_accuracy": None,
            "baseline_precision": None,
            "baseline_recall": None,
            "baseline_f1": None,
            "baseline_roc_auc": None,
            "model_algorithm": "not_applicable",
            "model_parameters": {},
            "model_accuracy": None,
            "model_precision": None,
            "model_recall": None,
            "model_f1": None,
            "model_roc_auc": None,
            "test_set_size": 0,
            "dependency_preflight": dep_preflight,
        }
        _write_model_metrics(metrics, output_dir)
        modeling_files.append(os.path.join(output_dir, "model_metrics.json"))

        _write_feature_importance([], output_dir)
        modeling_files.append(os.path.join(output_dir, "feature_importance.csv"))

        report = _build_modeling_report_na(reason, target_field, df, split_meta, metrics)
        _write_modeling_analysis_report(report, output_dir)
        modeling_files.append(os.path.join(output_dir, "modeling_analysis_report.md"))

        # v1.5.0: Write OOF placeholder files for not_applicable case
        _write_oof_placeholder_files(output_dir, modeling_files, reason)

        # v1.4.7: Add modeling_run_metadata.json to generated_files before writing
        modeling_files.append(os.path.join(output_dir, "modeling_run_metadata.json"))
        run_meta = {
            "skill_version": SKILL_VERSION,
            "upgrade_id": UPGRADE_ID,
            "mode": "modeling_data_mining",
            "source_file": file_path,
            "source_file_sha256": _compute_file_sha256(file_path),
            "target_field": target_field,
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "start_time": start_time_str,
            "end_time": end_time_str,
            "elapsed_seconds": max(0.0, round(time.time() - start_time, 2)),
            "generated_files": modeling_files,
            "dependency_preflight": dep_preflight,
        }
        _write_modeling_run_metadata(run_meta, output_dir)

        return modeling_files, split_meta, metrics, [], report, run_meta

    # --- Step 5: Check minimum sample size ---
    min_samples_needed = 10
    if len(df) < min_samples_needed:
        reason = f"有效样本数={len(df)}，低于最低要求{min_samples_needed}"
        mapping = _build_modeling_field_mapping(df, target_field, excluded_fields, training_completed=False)
        p = _write_modeling_field_mapping(mapping, output_dir)
        if p:
            modeling_files.append(p)

        split_meta = {
            "task_type": "binary_classification",
            "target_field": target_field,
            "random_seed": 42,
            "split_method": "not_applicable",
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "train_samples": 0,
            "test_samples": 0,
            "class_distribution_before_split": {str(k): int((valid_target == k).sum()) for k in unique_labels},
            "class_distribution_train": {},
            "class_distribution_test": {},
            "actual_feature_count": len(feature_cols),
            "excluded_fields": list(excluded_fields.keys()),
            "dependency_preflight": dep_preflight,
        }
        _write_modeling_split_metadata(split_meta, output_dir)
        modeling_files.append(os.path.join(output_dir, "modeling_split_metadata.json"))

        metrics = {
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "baseline_algorithm": "not_applicable",
            "baseline_accuracy": None,
            "baseline_precision": None,
            "baseline_recall": None,
            "baseline_f1": None,
            "baseline_roc_auc": None,
            "model_algorithm": "not_applicable",
            "model_parameters": {},
            "model_accuracy": None,
            "model_precision": None,
            "model_recall": None,
            "model_f1": None,
            "model_roc_auc": None,
            "test_set_size": 0,
            "dependency_preflight": dep_preflight,
        }
        _write_model_metrics(metrics, output_dir)
        modeling_files.append(os.path.join(output_dir, "model_metrics.json"))

        _write_feature_importance([], output_dir)
        modeling_files.append(os.path.join(output_dir, "feature_importance.csv"))

        report = _build_modeling_report_na(reason, target_field, df, split_meta, metrics)
        _write_modeling_analysis_report(report, output_dir)
        modeling_files.append(os.path.join(output_dir, "modeling_analysis_report.md"))

        # v1.5.0: Write OOF placeholder files for not_applicable case
        _write_oof_placeholder_files(output_dir, modeling_files, reason)

        # v1.4.7: Add modeling_run_metadata.json to generated_files before writing
        modeling_files.append(os.path.join(output_dir, "modeling_run_metadata.json"))
        run_meta = {
            "skill_version": SKILL_VERSION,
            "upgrade_id": UPGRADE_ID,
            "mode": "modeling_data_mining",
            "source_file": file_path,
            "source_file_sha256": _compute_file_sha256(file_path),
            "target_field": target_field,
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "start_time": start_time_str,
            "end_time": end_time_str,
            "elapsed_seconds": max(0.0, round(time.time() - start_time, 2)),
            "generated_files": modeling_files,
            "dependency_preflight": dep_preflight,
        }
        _write_modeling_run_metadata(run_meta, output_dir)

        return modeling_files, split_meta, metrics, [], report, run_meta

    # --- Step 6: Split first, then preprocess (v1.4.1 fix: no preprocessing leak) ---
    X_raw = df[feature_cols].copy()
    y = target_parsed.values

    numeric_feature_cols = []
    categorical_feature_cols = []
    for col in feature_cols:
        if pd.api.types.is_numeric_dtype(X_raw[col]):
            numeric_feature_cols.append(col)
        else:
            categorical_feature_cols.append(col)

    # Step 6a: Stratified train/test split BEFORE any preprocessing
    try:
        X_train_raw, X_test_raw, y_train, y_test = train_test_split(
            X_raw, y, test_size=0.3, random_state=42, stratify=y
        )
        split_method = "stratified_random"
    except ValueError:
        # Fall back to non-stratified if stratified fails
        X_train_raw, X_test_raw, y_train, y_test = train_test_split(
            X_raw, y, test_size=0.3, random_state=42
        )
        split_method = "random (分层失败，回退到随机切分)"

    # Class distributions
    def class_dist(y_vals):
        dist = {}
        for k in unique_labels:
            dist[str(k)] = int((y_vals == k).sum())
        return dist

    class_dist_before = class_dist(y)
    class_dist_train = class_dist(y_train)
    class_dist_test = class_dist(y_test)

    # Step 6b: Fit preprocessing on TRAINING SET only
    X_train_list = []
    X_test_list = []
    used_feature_names = []
    preprocessing_notes = []
    fitted_encoders = {}  # Store fitted encoders for metadata

    for col in numeric_feature_cols:
        # Fit median on training set only
        train_vals = pd.to_numeric(X_train_raw[col], errors="coerce")
        median_val = train_vals.median() if train_vals.notna().sum() > 0 else 0
        # Transform both sets using training-set median
        train_filled = train_vals.fillna(median_val)
        test_vals = pd.to_numeric(X_test_raw[col], errors="coerce").fillna(median_val)
        # Fit scaler on training set only
        scaler = StandardScaler()
        train_scaled = scaler.fit_transform(train_filled.values.reshape(-1, 1))
        test_scaled = scaler.transform(test_vals.values.reshape(-1, 1))
        X_train_list.append(train_scaled)
        X_test_list.append(test_scaled)
        used_feature_names.append(col)
        null_count = int(X_train_raw[col].isna().sum())
        if null_count > 0:
            preprocessing_notes.append(f"{col}: 缺失{null_count}条(训练集)，用中位数{median_val:.2f}填充，StandardScaler标准化")
        else:
            preprocessing_notes.append(f"{col}: StandardScaler标准化")

    for col in categorical_feature_cols:
        # Use OneHotEncoder with handle_unknown='ignore' fitted on training set only
        from sklearn.preprocessing import OneHotEncoder
        train_col = X_train_raw[col].astype(str).fillna("missing")
        test_col = X_test_raw[col].astype(str).fillna("missing")
        ohe = OneHotEncoder(handle_unknown='ignore', sparse_output=False)
        train_encoded = ohe.fit_transform(train_col.values.reshape(-1, 1))
        test_encoded = ohe.transform(test_col.values.reshape(-1, 1))
        X_train_list.append(train_encoded)
        X_test_list.append(test_encoded)
        used_feature_names.append(col)
        fitted_encoders[col] = ohe
        null_count = int(X_train_raw[col].isna().sum())
        if null_count > 0:
            preprocessing_notes.append(f"{col}: 缺失{null_count}条(训练集)，用'missing'填充，OneHotEncoder编码")
        else:
            preprocessing_notes.append(f"{col}: OneHotEncoder编码")

    if len(X_train_list) == 0:
        reason = "特征处理失败：无可用数值或分类特征"
        mapping = _build_modeling_field_mapping(df, target_field, excluded_fields, training_completed=False)
        p = _write_modeling_field_mapping(mapping, output_dir)
        if p:
            modeling_files.append(p)

        split_meta = {
            "task_type": "binary_classification",
            "target_field": target_field,
            "random_seed": 42,
            "split_method": "not_applicable",
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "train_samples": 0,
            "test_samples": 0,
            "class_distribution_before_split": {str(k): int((valid_target == k).sum()) for k in unique_labels},
            "class_distribution_train": {},
            "class_distribution_test": {},
            "actual_feature_count": 0,
            "excluded_fields": list(excluded_fields.keys()),
            "dependency_preflight": dep_preflight,
        }
        _write_modeling_split_metadata(split_meta, output_dir)
        modeling_files.append(os.path.join(output_dir, "modeling_split_metadata.json"))

        metrics = {
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "baseline_algorithm": "not_applicable",
            "baseline_accuracy": None,
            "baseline_precision": None,
            "baseline_recall": None,
            "baseline_f1": None,
            "baseline_roc_auc": None,
            "model_algorithm": "not_applicable",
            "model_parameters": {},
            "model_accuracy": None,
            "model_precision": None,
            "model_recall": None,
            "model_f1": None,
            "model_roc_auc": None,
            "test_set_size": 0,
            "dependency_preflight": dep_preflight,
        }
        _write_model_metrics(metrics, output_dir)
        modeling_files.append(os.path.join(output_dir, "model_metrics.json"))

        _write_feature_importance([], output_dir)
        modeling_files.append(os.path.join(output_dir, "feature_importance.csv"))

        report = _build_modeling_report_na(reason, target_field, df, split_meta, metrics)
        _write_modeling_analysis_report(report, output_dir)
        modeling_files.append(os.path.join(output_dir, "modeling_analysis_report.md"))

        # v1.5.0: Write OOF placeholder files for not_applicable case
        _write_oof_placeholder_files(output_dir, modeling_files, reason)

        # v1.4.7: Add modeling_run_metadata.json to generated_files before writing
        modeling_files.append(os.path.join(output_dir, "modeling_run_metadata.json"))
        run_meta = {
            "skill_version": SKILL_VERSION,
            "upgrade_id": UPGRADE_ID,
            "mode": "modeling_data_mining",
            "source_file": file_path,
            "source_file_sha256": _compute_file_sha256(file_path),
            "target_field": target_field,
            "modeling_status": "not_applicable",
            "not_applicable_reason": reason,
            "start_time": start_time_str,
            "end_time": end_time_str,
            "elapsed_seconds": max(0.0, round(time.time() - start_time, 2)),
            "generated_files": modeling_files,
            "dependency_preflight": dep_preflight,
        }
        _write_modeling_run_metadata(run_meta, output_dir)

        return modeling_files, split_meta, metrics, [], report, run_meta

    import numpy as np
    X_train = np.column_stack(X_train_list)
    X_test = np.column_stack(X_test_list)

    # --- Step 7: Compute majority class baseline on TEST SET ---
    majority_label = max(class_dist_train, key=class_dist_train.get)
    majority_label_val = int(majority_label)
    baseline_pred = np.full_like(y_test, majority_label_val)
    try:
        baseline_accuracy = accuracy_score(y_test, baseline_pred)
        baseline_precision = precision_score(y_test, baseline_pred, zero_division=0)
        baseline_recall = recall_score(y_test, baseline_pred, zero_division=0)
        baseline_f1 = f1_score(y_test, baseline_pred, zero_division=0)
    except Exception:
        baseline_accuracy = None
        baseline_precision = None
        baseline_recall = None
        baseline_f1 = None

    baseline_roc_auc = None  # Baseline (single-class prediction) cannot compute ROC-AUC

    # --- Step 8: Train LogisticRegression ---
    model = LogisticRegression(random_state=42, max_iter=1000, solver="lbfgs")
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)

    # --- Step 9: Compute test-set metrics ---
    model_accuracy = accuracy_score(y_test, y_pred)
    model_precision = precision_score(y_test, y_pred, zero_division=0)
    model_recall = recall_score(y_test, y_pred, zero_division=0)
    model_f1 = f1_score(y_test, y_pred, zero_division=0)

    # ROC-AUC: only if both classes present in test set
    model_roc_auc = None
    roc_auc_reason = ""
    if len(np.unique(y_test)) == 2:
        try:
            y_prob = model.predict_proba(X_test)[:, 1]
            model_roc_auc = float(roc_auc_score(y_test, y_prob))
        except Exception:
            model_roc_auc = None
            roc_auc_reason = "ROC-AUC 计算失败"
    else:
        roc_auc_reason = "测试集中仅存在一个类别，无法计算 ROC-AUC"

    # --- Step 10: Feature importance (coefficients) with full traceability ---
    # Build encoded feature name list: numeric fields keep original name,
    # categorical fields use OneHotEncoder's get_feature_names_out()
    encoded_feature_names = []
    encoded_feature_mapping = []  # For modeling_split_metadata.json

    for col in numeric_feature_cols:
        encoded_feature_names.append(col)
        encoded_feature_mapping.append({
            "encoded_feature": col,
            "source_column": col,
            "feature_level": "encoded",
        })

    for col in categorical_feature_cols:
        enc = fitted_encoders[col]
        if hasattr(enc, 'get_feature_names_out'):
            cat_names = enc.get_feature_names_out([col])
        else:
            cat_names = [f"{col}_{i}" for i in range(enc.categories_[0].shape[0])]
        for cname in cat_names:
            encoded_feature_names.append(cname)
            encoded_feature_mapping.append({
                "encoded_feature": cname,
                "source_column": col,
                "feature_level": "encoded",
            })

    importance_data = []
    if len(encoded_feature_names) > 0:
        coefs = model.coef_[0]
        # A. Encoded component detail records
        for i, efname in enumerate(encoded_feature_names):
            importance_data.append({
                "feature": efname,
                "importance": float(abs(coefs[i])),
                "coefficient": float(coefs[i]),
                "record_type": "encoded_component",
                "source_column": encoded_feature_mapping[i]["source_column"],
                "feature_level": "encoded",
                "aggregation_method": "not_applicable",
                "notes": "编码后模型特征的真实系数，不能将其解释为因果效应"
            })

        # B. Source feature summary records
        # Group encoded components by source_column
        from collections import defaultdict
        source_groups = defaultdict(list)
        for imp in importance_data:
            source_groups[imp["source_column"]].append(imp)

        for col in used_feature_names:
            group = source_groups.get(col, [])
            if len(group) == 1:
                # Numeric field (single encoded dimension)
                imp = group[0]
                importance_data.append({
                    "feature": col,
                    "importance": imp["importance"],
                    "coefficient": imp["coefficient"],
                    "record_type": "source_feature_summary",
                    "source_column": col,
                    "feature_level": "source",
                    "aggregation_method": "direct_coefficient",
                    "notes": "数值字段直接系数，反映该字段对模型决策的预测相关性"
                })
            else:
                # Categorical field (multiple OneHot dimensions)
                total_importance = sum(g["importance"] for g in group)
                importance_data.append({
                    "feature": col,
                    "importance": total_importance,
                    "coefficient": "not_applicable",
                    "record_type": "source_feature_summary",
                    "source_column": col,
                    "feature_level": "source",
                    "aggregation_method": "sum_abs_onehot_coefficients",
                    "notes": "分类字段汇总重要性用于比较模型对该字段各类别的整体依赖度，不代表任一类别的单向因果效应"
                })

        # Sort by importance descending (encoded components within each source group stay together)
        # We sort source summaries by importance, then encoded components follow their source order
        # Actually, let's sort all records by importance descending
        importance_data.sort(key=lambda x: (0 if x["record_type"] == "source_feature_summary" else 1,
                                            -x["importance"] if isinstance(x["importance"], (int, float)) else 0))

    # Compute encoded feature count
    encoded_feature_count = len(encoded_feature_names)

    # --- Step 11: Write all modeling output files ---
    mapping = _build_modeling_field_mapping(df, target_field, excluded_fields, training_completed=True)
    p = _write_modeling_field_mapping(mapping, output_dir)
    if p:
        modeling_files.append(p)

    split_meta = {
        "task_type": "binary_classification",
        "target_field": target_field,
        "random_seed": 42,
        "split_method": split_method,
        "modeling_status": "completed",
        "not_applicable_reason": "",
        "train_samples": len(y_train),
        "test_samples": len(y_test),
        "class_distribution_before_split": class_dist_before,
        "class_distribution_train": class_dist_train,
        "class_distribution_test": class_dist_test,
        "actual_feature_count": len(used_feature_names),
        "encoded_feature_count": encoded_feature_count,
        "excluded_fields": list(excluded_fields.keys()),
        "preprocessing": {
            "fit_scope": "training_only",
            "numeric_features": numeric_feature_cols,
            "categorical_features": categorical_feature_cols,
            "preprocessing_notes": preprocessing_notes,
            "numeric_imputation": "training_set_median",
            "categorical_encoding": "OneHotEncoder(handle_unknown='ignore')_fitted_on_training_set",
            "feature_scaling": "StandardScaler_fitted_on_training_set",
            "encoded_feature_mapping": encoded_feature_mapping,
        },
        "dependency_preflight": dep_preflight,
    }
    _write_modeling_split_metadata(split_meta, output_dir)
    modeling_files.append(os.path.join(output_dir, "modeling_split_metadata.json"))

    metrics = {
        "modeling_status": "completed",
        "not_applicable_reason": "",
        "baseline_algorithm": "多数类基线 (majority_class)",
        "baseline_accuracy": float(baseline_accuracy) if baseline_accuracy is not None else None,
        "baseline_precision": float(baseline_precision) if baseline_precision is not None else None,
        "baseline_recall": float(baseline_recall) if baseline_recall is not None else None,
        "baseline_f1": float(baseline_f1) if baseline_f1 is not None else None,
        "baseline_roc_auc": None,
        "baseline_roc_auc_reason": "多数类基线仅预测单一类别，无法计算 ROC-AUC",
        "model_algorithm": "LogisticRegression",
        "model_parameters": {
            "random_state": 42,
            "max_iter": 1000,
            "solver": "lbfgs",
            "feature_scaling": "StandardScaler",
        },
        "model_accuracy": float(model_accuracy) if model_accuracy is not None else None,
        "model_precision": float(model_precision) if model_precision is not None else None,
        "model_recall": float(model_recall) if model_recall is not None else None,
        "model_f1": float(model_f1) if model_f1 is not None else None,
        "model_roc_auc": float(model_roc_auc) if model_roc_auc is not None else None,
        "model_roc_auc_reason": roc_auc_reason if roc_auc_reason else "",
        "test_set_size": len(y_test),
        "dependency_preflight": dep_preflight,
    }
    _write_model_metrics(metrics, output_dir)
    modeling_files.append(os.path.join(output_dir, "model_metrics.json"))

    _write_feature_importance(importance_data, output_dir)
    modeling_files.append(os.path.join(output_dir, "feature_importance.csv"))

    report = _build_modeling_report(target_field, df, split_meta, metrics, importance_data,
                                     excluded_fields, mapping)
    _write_modeling_analysis_report(report, output_dir)
    modeling_files.append(os.path.join(output_dir, "modeling_analysis_report.md"))

    # Compute SHA-256 using shared helper
    sha256_hash = _compute_file_sha256(file_path)

    # --- v1.5.0 (UP-009): OOF validation within training partition ---
    # Determine positive class label (the class with label 1, or the minority class)
    pos_labels = [k for k in unique_labels if k == 1]
    positive_class_label = str(pos_labels[0]) if pos_labels else str(max(unique_labels))

    # Get original train/test indices from the split
    # We need to track which rows went to train vs test
    # Reconstruct: X_train_raw and X_test_raw were created from X_raw which is df[feature_cols]
    # The original DataFrame indices are preserved in X_train_raw.index and X_test_raw.index
    train_indices = X_train_raw.index.tolist()
    test_indices = X_test_raw.index.tolist()

    validation_metrics, fold_rows, oof_pred_rows, oof_files = _run_oof_validation(
        df, target_field, output_dir, excluded_fields, feature_cols,
        numeric_feature_cols, categorical_feature_cols, unique_labels,
        positive_class_label, file_path, start_time, start_time_str,
        X_train_raw, y_train, X_test_raw, y_test, train_indices, test_indices
    )

    # Add OOF files to modeling files list
    for f in oof_files:
        if f not in modeling_files:
            modeling_files.append(f)

    # v1.5.1 (UP-009-FIX): Always append OOF section (completed or not_applicable)
    oof_section = _build_oof_report_section(validation_metrics, fold_rows, metrics)
    report += oof_section
    _write_modeling_analysis_report(report, output_dir)

    end_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # v1.4.7: Add modeling_run_metadata.json to generated_files before writing
    modeling_files.append(os.path.join(output_dir, "modeling_run_metadata.json"))
    run_meta = {
        "skill_version": SKILL_VERSION,
        "upgrade_id": UPGRADE_ID,
        "mode": "modeling_data_mining",
        "source_file": file_path,
        "source_file_sha256": sha256_hash,
        "target_field": target_field,
        "modeling_status": "completed",
        "not_applicable_reason": "",
        "start_time": start_time_str,
        "end_time": end_time_str,
        "elapsed_seconds": max(0.0, round(time.time() - start_time, 2)),
        "generated_files": modeling_files,
        "dependency_preflight": dep_preflight,
    }
    _write_modeling_run_metadata(run_meta, output_dir)

    return modeling_files, split_meta, metrics, importance_data, report, run_meta


def _build_modeling_report(target_field, df, split_meta, metrics, importance_data,
                            excluded_fields, mapping):
    """Build modeling analysis report for successful modeling."""
    lines = []
    lines.append("# 建模分析报告\n")
    lines.append(f"**分析时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    lines.append(f"**版本**: v{SKILL_VERSION} ({UPGRADE_ID})\n")
    lines.append(f"**分析模式**: 建模数据挖掘师 - 二分类\n")
    lines.append(f"**目标字段**: {target_field}\n")
    lines.append("")

    lines.append("## 1. 数据概况\n")
    lines.append(f"- 数据行数: {len(df)}")
    lines.append(f"- 数据列数: {len(df.columns)}")
    lines.append(f"- 目标字段: {target_field}")
    lines.append(f"- 目标标签分布: {split_meta['class_distribution_before_split']}")
    lines.append("")

    lines.append("## 2. 特征处理\n")
    lines.append(f"- 实际使用特征数: {split_meta['actual_feature_count']}")
    lines.append(f"- 排除字段数: {len(excluded_fields)}")
    lines.append(f"- 排除字段: {', '.join(excluded_fields.keys())}")
    lines.append("")
    lines.append("### 预处理边界\n")
    lines.append(f"- 预处理拟合范围: {split_meta.get('preprocessing', {}).get('fit_scope', 'unknown')}")
    lines.append("- 数值特征中位数填充和StandardScaler标准化仅在训练集拟合")
    lines.append("- 分类特征OneHotEncoder仅在训练集拟合，测试集仅transform")
    lines.append("")
    lines.append("### 排除原因\n")
    for col, reason in excluded_fields.items():
        lines.append(f"- {col}: {reason}")
    lines.append("")
    if split_meta.get("preprocessing", {}).get("preprocessing_notes"):
        lines.append("### 预处理说明\n")
        for note in split_meta["preprocessing"]["preprocessing_notes"]:
            lines.append(f"- {note}")
        lines.append("")

    lines.append("## 3. 数据切分\n")
    lines.append(f"- 切分方法: {split_meta['split_method']}")
    lines.append(f"- 随机种子: {split_meta['random_seed']}")
    lines.append(f"- 训练集样本数: {split_meta['train_samples']}")
    lines.append(f"- 测试集样本数: {split_meta['test_samples']}")
    lines.append(f"- 训练集类别分布: {split_meta['class_distribution_train']}")
    lines.append(f"- 测试集类别分布: {split_meta['class_distribution_test']}")
    lines.append("")

    lines.append("## 4. 模型评估\n")
    lines.append("### 多数类基线（基于测试集）\n")
    lines.append(f"- 算法: {metrics['baseline_algorithm']}")
    if metrics['baseline_accuracy'] is not None:
        lines.append(f"- Accuracy: {metrics['baseline_accuracy']:.4f}")
    if metrics['baseline_precision'] is not None:
        lines.append(f"- Precision: {metrics['baseline_precision']:.4f}")
    if metrics['baseline_recall'] is not None:
        lines.append(f"- Recall: {metrics['baseline_recall']:.4f}")
    if metrics['baseline_f1'] is not None:
        lines.append(f"- F1: {metrics['baseline_f1']:.4f}")
    lines.append("")

    lines.append("### LogisticRegression 模型\n")
    lines.append(f"- 算法: {metrics['model_algorithm']}")
    lines.append(f"- 参数: {metrics['model_parameters']}")
    if metrics['model_accuracy'] is not None:
        lines.append(f"- Accuracy: {metrics['model_accuracy']:.4f}")
    if metrics['model_precision'] is not None:
        lines.append(f"- Precision: {metrics['model_precision']:.4f}")
    if metrics['model_recall'] is not None:
        lines.append(f"- Recall: {metrics['model_recall']:.4f}")
    if metrics['model_f1'] is not None:
        lines.append(f"- F1: {metrics['model_f1']:.4f}")
    if metrics['model_roc_auc'] is not None:
        lines.append(f"- ROC-AUC: {metrics['model_roc_auc']:.4f}")
    elif metrics.get('model_roc_auc_reason'):
        lines.append(f"- ROC-AUC: 不适用 ({metrics['model_roc_auc_reason']})")
    lines.append("")

    lines.append("## 5. 特征重要性\n")
    if importance_data:
        # Separate encoded components and source summaries
        encoded_imps = [r for r in importance_data if r.get("record_type") == "encoded_component"]
        source_imps = [r for r in importance_data if r.get("record_type") == "source_feature_summary"]

        if source_imps:
            lines.append("### 原始字段业务汇总\n")
            lines.append("| 原始字段 | 重要性 | 系数 | 聚合口径 |")
            lines.append("|----------|--------|------|----------|")
            for imp in source_imps:
                coef_str = f"{imp['coefficient']:.4f}" if isinstance(imp['coefficient'], (int, float)) else str(imp['coefficient'])
                lines.append(f"| {imp['feature']} | {imp['importance']:.4f} | {coef_str} | {imp['aggregation_method']} |")
            lines.append("")
            lines.append("**口径说明**:")
            lines.append("- 数值字段使用 `direct_coefficient`：直接使用 LogisticRegression 原始系数，反映该字段对模型决策的预测相关性。")
            lines.append("- 分类字段使用 `sum_abs_onehot_coefficients`：汇总重要性等于其所有 One-Hot 编码维度的 |系数| 之和，用于比较模型对该字段各类别的整体依赖度，不代表任一类别的单向因果效应。")
            lines.append("")

        if encoded_imps:
            lines.append("### 编码特征明细\n")
            lines.append("| 编码特征 | 来源字段 | 重要性 | 系数 |")
            lines.append("|----------|----------|--------|------|")
            for imp in encoded_imps:
                lines.append(f"| {imp['feature']} | {imp['source_column']} | {imp['importance']:.4f} | {imp['coefficient']:.4f} |")
            lines.append("")
            lines.append("**说明**: 以上为模型实际使用的编码后特征维度的真实系数，不能将其解释为因果效应。")
            lines.append("")

        lines.append("### 特征重要性边界\n")
        lines.append("- 以上结果显示的是预测相关性，不代表因果关系。")
        lines.append("- 特征重要性基于 LogisticRegression 系数，反映的是特征对模型决策的相对影响。")
        lines.append("- 分类字段的多个 One-Hot 维度共享同一原始字段的汇总重要性，但各自有独立的系数方向。")
        lines.append("")
    else:
        lines.append("无法计算特征重要性。")
    lines.append("")

    lines.append("## 6. 限制与注意事项\n")
    lines.append("- 以上结果显示的是预测相关性，不代表因果关系。")
    lines.append("- 模型评估指标基于留出的测试集计算，不代表运营收益或上线效果。")
    lines.append("- 特征重要性基于 LogisticRegression 系数，反映的是特征对模型决策的相对影响。")
    lines.append("- 未执行超参数调优、交叉验证或特征选择。")
    lines.append("- 分类特征使用 OneHotEncoder(handle_unknown='ignore') 编码，数值特征使用 StandardScaler 标准化。")
    lines.append("- 所有预处理仅在训练集拟合，测试集仅做变换，无数据泄漏。")
    lines.append("- 缺失值使用中位数（数值）或 'missing'（分类）填充。")
    lines.append("- 特征重要性包含两类记录：编码特征明细（每个编码维度的真实系数）和原始字段业务汇总（面向业务的聚合口径）。")
    lines.append("")

    lines.append("## 7. 产物清单\n")
    lines.append("| 文件 | 说明 |")
    lines.append("|------|------|")
    lines.append("| modeling_field_mapping.csv | 建模字段映射 |")
    lines.append("| modeling_split_metadata.json | 数据切分元数据 |")
    lines.append("| model_metrics.json | 模型评估指标 |")
    lines.append("| feature_importance.csv | 特征重要性 |")
    lines.append("| modeling_analysis_report.md | 建模分析报告（本文件） |")
    lines.append("| modeling_run_metadata.json | 建模运行元数据 |")
    lines.append("| model_validation_metrics.json | 折外验证汇总指标 |")
    lines.append("| model_validation_fold_metrics.csv | 每折验证指标 |")
    lines.append("| model_oof_predictions.csv | 折外预测结果 |")
    lines.append("")

    return "\n".join(lines)


def _build_modeling_report_na(reason, target_field, df, split_meta, metrics, is_dependency_issue=False):
    """Build modeling analysis report for not_applicable case.

    If is_dependency_issue is True, the report distinguishes environment dependency
    issues from data quality issues and directs the user to the environment administrator.
    """
    lines = []
    lines.append("# 建模分析报告\n")
    lines.append(f"**分析时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    lines.append(f"**版本**: v{SKILL_VERSION} ({UPGRADE_ID})\n")
    lines.append(f"**分析模式**: 建模数据挖掘师 - 二分类\n")
    lines.append(f"**目标字段**: {target_field}\n")
    lines.append("")

    lines.append("## 状态：无法建模\n")
    lines.append(f"**原因**: {reason}\n")
    lines.append("")

    lines.append("## 1. 数据概况\n")
    lines.append(f"- 数据行数: {len(df)}")
    lines.append(f"- 数据列数: {len(df.columns)}")
    lines.append(f"- 目标字段: {target_field}")
    if split_meta.get("class_distribution_before_split"):
        lines.append(f"- 目标标签分布: {split_meta['class_distribution_before_split']}")
    lines.append(f"- 实际参与模型训练的特征数: 0")
    lines.append("")

    if is_dependency_issue:
        lines.append("## 2. 环境依赖限制\n")
        lines.append("本次无法建模的原因是**运行环境依赖问题**，而非数据质量问题。\n")
        lines.append("请由 WorkBuddy 环境管理员安装或升级依赖后重试。\n")
        lines.append("")
        lines.append("### 依赖要求\n")
        lines.append("- scikit-learn: >=1.2,<2.0")
        lines.append("")
        dep = metrics.get("dependency_preflight", {})
        if dep:
            lines.append("### 预检详情\n")
            lines.append("每个检查项的状态含义：")
            lines.append("- passed: 检查已实际执行且通过")
            lines.append("- failed: 检查已实际执行但失败")
            lines.append("- not_run: 因前序检查或业务前置条件失败，未执行本检查")
            lines.append("")
            lines.append(f"- import_check: {dep.get('import_check', 'unknown')}")
            lines.append(f"- version_check: {dep.get('version_check', 'unknown')}")
            lines.append(f"- onehot_api_check: {dep.get('onehot_api_check', 'unknown')}")
            lines.append(f"- logistic_regression_api_check: {dep.get('logistic_regression_api_check', 'unknown')}")
            lines.append(f"- 检测版本: {dep.get('scikit_learn_version', 'null')}")
            lines.append(f"- Python 版本: {dep.get('python_version', 'unknown')}")
            lines.append("")
    else:
        lines.append("## 2. 下一步建议\n")
        lines.append("- 确认目标字段名称是否正确")
        lines.append("- 确认数据包含目标字段且标签为二分类")
        lines.append("- 确保数据量充足（建议至少10条有效样本）")
        lines.append("- 检查数据中是否包含可用于预测的特征字段")
        lines.append("")

    lines.append("## 3. 折外验证与预测审阅\n")
    lines.append("**状态**: 折外验证不适用\n")
    lines.append(f"**原因**: 基础建模不适用（{reason}），折外验证同样不适用\n")
    lines.append("")

    lines.append("## 4. 产物清单\n")
    lines.append("| 文件 | 说明 |")
    lines.append("|------|------|")
    lines.append("| modeling_field_mapping.csv | 建模字段映射 |")
    lines.append("| modeling_split_metadata.json | 数据切分元数据 |")
    lines.append("| model_metrics.json | 模型评估指标 |")
    lines.append("| feature_importance.csv | 特征重要性 |")
    lines.append("| modeling_analysis_report.md | 建模分析报告（本文件） |")
    lines.append("| modeling_run_metadata.json | 建模运行元数据 |")
    lines.append("| model_validation_metrics.json | 折外验证汇总指标 |")
    lines.append("| model_validation_fold_metrics.csv | 每折验证指标 |")
    lines.append("| model_oof_predictions.csv | 折外预测结果 |")
    lines.append("")

    return "\n".join(lines)


# Main analysis function

# ============================================================
# v1.6.0 (UP-010) — Big Data Analyst Mode
# ============================================================

# v1.6.2 (UP-010-FIX-2) — Controlled date parse error for audit trail
class BigdataDateParseError(Exception):
    """Controlled exception for date parsing failures in bigdata analyst mode.

    Carries the field name, processing stage, and original error summary
    so the caller can produce an auditable failure record instead of
    silently degrading the field to categorical.
    """
    def __init__(self, field_name, stage, original_error):
        self.field_name = field_name
        self.stage = stage  # "first_chunk_type_discrimination" or "chunk_trend_aggregation"
        self.original_error = str(original_error)
        msg = (
            f"大数据日期解析失败: 字段='{field_name}', "
            f"阶段='{stage}', 原始错误={original_error}"
        )
        super().__init__(msg)


BIGDATA_DEFAULT_CHUNK_SIZE = 50000
BIGDATA_CATEGORY_LIMIT = 5000


def _parse_date_series(series, field_name="unknown", stage="unknown"):
    """Shared date parsing helper for bigdata analyst mode.

    Attempts to parse a pandas Series as dates using format="mixed" first,
    falling back to format-inference parsing if format="mixed" is unsupported.

    Strict exception boundary (v1.6.2):
    - Only TypeError from format="mixed" triggers the fallback.
    - Any other exception raises BigdataDateParseError with field_name,
      stage, and original error — never silently returns empty results.

    Returns (parsed_series, success_count, total_count, error_message).
    error_message is empty on success, or describes the issue on failure.
    """
    total = len(series.dropna())
    if total == 0:
        return pd.Series([pd.NaT] * len(series), index=series.index), 0, 0, "series is empty"

    try:
        parsed = pd.to_datetime(series, errors="coerce", format="mixed")
    except TypeError:
        # format="mixed" not supported in this pandas version — fallback
        try:
            parsed = pd.to_datetime(series, errors="coerce")
        except Exception as e:
            raise BigdataDateParseError(field_name, stage, e)
    except Exception as e:
        # Any other exception is unexpected — raise controlled error
        raise BigdataDateParseError(field_name, stage, e)

    success = int(parsed.notna().sum())
    return parsed, success, total, ""


# v1.8.0 (UP-012) — Expanding-window rolling time validation
ROLLING_STEP_MONTHS = 3
ROLLING_MIN_TRAINING_MONTHS = 12
ROLLING_MIN_COMPLETE_WINDOWS = 2

# v1.9.0 (UP-013) — Forecast applicability risk assessment
# Risk rules are diagnostic-only. They never change the fixed OLS forecast
# values, training method, or model-selection behavior.
RISK_SCHEMA_VERSION = "1.0"
RISK_MONTHLY_PATTERN_SHARE_THRESHOLD = 0.20
RISK_RECENT_PATTERN_SHIFT_RATIO_THRESHOLD = 1.50
RISK_RULE_B_MIN_MONTHS = 24
RISK_RULE_B_MIN_OBS_PER_MONTH = 2
RISK_RULE_C_MIN_MONTHS = 18
RISK_RULE_C_MIN_L = 3
RISK_RULE_C_MAX_L = 6


def _assess_rule_a_rolling_baseline(rolling_result):
    """Rule A: rolling backtest OLS underperforms the naive baseline.

    Reuses the cross-window relative MAE comparison from
    bigdata_forecast_reliability.json (passed in as rolling_result). It does
    NOT recompute any rolling window; it only reads the already-computed
    cross-window summary.

    Returns a signal dict with code, status, evidence, plain_language.
    """
    window_count = rolling_result.get("window_count", 0)
    relative = rolling_result.get("relative_comparison", "")
    cross = rolling_result.get("cross_window_summary", {}) or {}
    linear_mae = cross.get("linear_mae")
    naive_mae = cross.get("naive_mae")

    evidence = {
        "rolling_window_count": window_count,
        "linear_cross_window_mae": linear_mae,
        "naive_cross_window_mae": naive_mae,
        "relative_comparison": relative,
        "data_source_file": "bigdata_forecast_reliability.json",
    }

    if window_count < 2:
        return {
            "code": "rolling_evidence_insufficient",
            "status": "insufficient_evidence",
            "evidence": evidence,
            "plain_language": (
                "完整滚动窗口数不足 2 个，无法进行跨窗口稳定性比较。"
                "这是稳定性证据不足，不是模型失败信号。"
            ),
        }

    if relative == "linear_higher_mae_than_naive":
        return {
            "code": "rolling_baseline_underperformance",
            "status": "signal",
            "evidence": evidence,
            "plain_language": "滚动回测中，OLS 的平均绝对误差高于朴素基线。",
        }

    return {
        "code": "rolling_baseline_underperformance",
        "status": "not_triggered",
        "evidence": evidence,
        "plain_language": "滚动回测中，OLS 的平均绝对误差不高于朴素基线。",
    }


def _assess_rule_b_repeating_monthly_pattern(monthly_sequence):
    """Rule B: repeating monthly pattern candidate.

    Hints that the fixed linear trend may miss repeating monthly fluctuation.
    It is NOT a formal seasonality test and never states confirmed seasonality.

    Applicability: >= 24 continuous months; each natural month (1-12) appears
    >= 2 times; full-history OLS residuals have non-zero variance.

    monthly_pattern_share = grouped residual explained SS / total residual SS.
    signal when monthly_pattern_share >= 0.20.
    """
    n = len(monthly_sequence)
    evidence = {
        "historical_month_count": n,
        "monthly_observation_counts": {},
        "monthly_pattern_share": None,
        "threshold": RISK_MONTHLY_PATTERN_SHARE_THRESHOLD,
        "total_residual_ss": None,
        "grouped_explained_ss": None,
    }

    if n < RISK_RULE_B_MIN_MONTHS:
        return {
            "code": "repeating_monthly_pattern_candidate",
            "status": "not_applicable",
            "evidence": evidence,
            "plain_language": (
                "历史连续月数不足 {} 个月（实际 {} 个月），无法评估重复月度模式候选。"
            ).format(RISK_RULE_B_MIN_MONTHS, n),
        }

    # Count observations per natural month (1-12)
    month_counts = {}
    for month_str, _ in monthly_sequence:
        m = int(month_str.split("-")[1])
        month_counts[m] = month_counts.get(m, 0) + 1
    evidence["monthly_observation_counts"] = {
        str(m): month_counts.get(m, 0) for m in range(1, 13)
    }
    if any(month_counts.get(m, 0) < RISK_RULE_B_MIN_OBS_PER_MONTH for m in range(1, 13)):
        return {
            "code": "repeating_monthly_pattern_candidate",
            "status": "insufficient_evidence",
            "evidence": evidence,
            "plain_language": (
                "存在某个自然月出现次数少于 {} 次，无法评估重复月度模式候选。"
            ).format(RISK_RULE_B_MIN_OBS_PER_MONTH),
        }

    # Fit full-history fixed OLS trend (same definition as the forecast flow)
    indices = list(range(n))
    values = [v for _, v in monthly_sequence]
    intercept, slope = _fit_ols_linear_trend(indices, values)
    residuals = [values[i] - (intercept + slope * indices[i]) for i in range(n)]

    total_residual_ss = sum(r * r for r in residuals)
    evidence["total_residual_ss"] = round(total_residual_ss, 6)
    if total_residual_ss <= 0:
        return {
            "code": "repeating_monthly_pattern_candidate",
            "status": "not_applicable",
            "evidence": evidence,
            "plain_language": (
                "全历史 OLS 残差平方和为零（数据完全落在固定线性趋势上），"
                "不存在可评估的月度波动，重复月度模式候选不适用。"
            ),
        }

    # Group residuals by natural month and compute grouped explained SS
    month_residuals = {}
    for i, (month_str, _) in enumerate(monthly_sequence):
        m = int(month_str.split("-")[1])
        month_residuals.setdefault(m, []).append(residuals[i])
    month_means = {m: sum(vals) / len(vals) for m, vals in month_residuals.items()}
    grouped_explained_ss = 0.0
    for m, vals in month_residuals.items():
        mean = month_means[m]
        grouped_explained_ss += len(vals) * (mean * mean)
    evidence["grouped_explained_ss"] = round(grouped_explained_ss, 6)

    monthly_pattern_share = grouped_explained_ss / total_residual_ss
    evidence["monthly_pattern_share"] = round(monthly_pattern_share, 6)

    if monthly_pattern_share >= RISK_MONTHLY_PATTERN_SHARE_THRESHOLD:
        return {
            "code": "repeating_monthly_pattern_candidate",
            "status": "signal",
            "evidence": evidence,
            "plain_language": (
                "重复月度模式候选：按自然月分组的残差均值解释了较大比例的残差波动，"
                "当前固定线性趋势模型未建模季节性，建议人工复核。"
            ),
        }

    return {
        "code": "repeating_monthly_pattern_candidate",
        "status": "not_triggered",
        "evidence": evidence,
        "plain_language": "未发现明显的重复月度模式候选。",
    }


def _assess_rule_c_recent_pattern_change(monthly_sequence, holdout_periods):
    """Rule C: recent pattern change candidate.

    Hints that recent data may have shifted relative to the prior trend
    relationship. It is NOT a structural-break cause diagnosis.

    Applicability: >= 18 continuous months; L = min(6, holdout_periods) with
    L >= 3; full-history OLS mean absolute residual > 0.

    recent_pattern_shift_ratio = abs(recent window mean residual - prior
    window mean residual) / full history mean absolute residual.
    signal when recent_pattern_shift_ratio >= 1.50.
    """
    n = len(monthly_sequence)
    L = min(RISK_RULE_C_MAX_L, holdout_periods)
    evidence = {
        "historical_month_count": n,
        "L": L,
        "recent_window_start_month": None,
        "recent_window_end_month": None,
        "prior_window_start_month": None,
        "prior_window_end_month": None,
        "recent_window_mean_residual": None,
        "prior_window_mean_residual": None,
        "full_history_mean_abs_residual": None,
        "recent_pattern_shift_ratio": None,
        "threshold": RISK_RECENT_PATTERN_SHIFT_RATIO_THRESHOLD,
    }

    if n < RISK_RULE_C_MIN_MONTHS:
        return {
            "code": "recent_pattern_change_candidate",
            "status": "not_applicable",
            "evidence": evidence,
            "plain_language": (
                "历史连续月数不足 {} 个月（实际 {} 个月），无法评估近期模式变化候选。"
            ).format(RISK_RULE_C_MIN_MONTHS, n),
        }
    if L < RISK_RULE_C_MIN_L:
        return {
            "code": "recent_pattern_change_candidate",
            "status": "not_applicable",
            "evidence": evidence,
            "plain_language": (
                "L = min(6, 留出期) = {} 小于 {}，无法评估近期模式变化候选。"
            ).format(L, RISK_RULE_C_MIN_L),
        }

    # Fit full-history fixed OLS trend
    indices = list(range(n))
    values = [v for _, v in monthly_sequence]
    intercept, slope = _fit_ols_linear_trend(indices, values)
    residuals = [values[i] - (intercept + slope * indices[i]) for i in range(n)]

    full_mean_abs_residual = sum(abs(r) for r in residuals) / n
    evidence["full_history_mean_abs_residual"] = round(full_mean_abs_residual, 6)
    if full_mean_abs_residual <= 0:
        return {
            "code": "recent_pattern_change_candidate",
            "status": "not_applicable",
            "evidence": evidence,
            "plain_language": (
                "全历史 OLS 残差平均绝对值（MAE）为零，不存在可评估的残差波动，"
                "近期模式变化候选不适用。"
            ),
        }

    recent_window = residuals[n - L:]
    prior_window = residuals[n - 2 * L:n - L]
    recent_mean = sum(recent_window) / L
    prior_mean = sum(prior_window) / L
    evidence["recent_window_start_month"] = monthly_sequence[n - L][0]
    evidence["recent_window_end_month"] = monthly_sequence[n - 1][0]
    evidence["prior_window_start_month"] = monthly_sequence[n - 2 * L][0]
    evidence["prior_window_end_month"] = monthly_sequence[n - L - 1][0]
    evidence["recent_window_mean_residual"] = round(recent_mean, 6)
    evidence["prior_window_mean_residual"] = round(prior_mean, 6)

    recent_pattern_shift_ratio = abs(recent_mean - prior_mean) / full_mean_abs_residual
    evidence["recent_pattern_shift_ratio"] = round(recent_pattern_shift_ratio, 6)

    if recent_pattern_shift_ratio >= RISK_RECENT_PATTERN_SHIFT_RATIO_THRESHOLD:
        return {
            "code": "recent_pattern_change_candidate",
            "status": "signal",
            "evidence": evidence,
            "plain_language": (
                "近期模式变化候选，可能影响线性外推：最近 {} 个月的平均残差与"
                "其前 {} 个月相比出现较大偏移，建议人工结合业务事件复核。"
            ).format(L, L),
        }

    return {
        "code": "recent_pattern_change_candidate",
        "status": "not_triggered",
        "evidence": evidence,
        "plain_language": "未发现明显的近期模式变化候选。",
    }


def _compute_risk_assessment(monthly_sequence, holdout_periods, rolling_result,
                             forecast_status, not_applicable_reason,
                             skill_version, upgrade_id, input_sha256,
                             resolved_date_field, resolved_forecast_field,
                             forecast_field=None):
    """Compute the full forecast applicability risk assessment.

    Only runs inside the bigdata forecast flow. Reuses the already-computed
    monthly_sequence (from the chunked full scan's monthly aggregation) and the
    already-computed rolling_result. It never re-reads the full CSV, never keeps
    raw rows in memory, and never samples.

    v1.9.1 (UP-013-FIX): The risk function no longer accepts a raw file path and
    never calls _compute_file_sha256, open, pandas.read_csv, Path.read_*, or any
    other raw-input read interface. Its input_sha256 comes from the plain string
    already computed once in the bigdata main flow and passed in here.

    Returns an OrderedDict with the stable risk-assessment schema.
    """
    assessment = OrderedDict()
    assessment["schema_version"] = RISK_SCHEMA_VERSION
    assessment["skill_version"] = skill_version
    assessment["upgrade_id"] = upgrade_id
    assessment["input_sha256"] = input_sha256
    assessment["date_field"] = resolved_date_field if resolved_date_field else None
    assessment["forecast_field"] = resolved_forecast_field if resolved_forecast_field else forecast_field

    basis = OrderedDict()
    basis["monthly_aggregate_only"] = True
    basis["source_rows_rescanned"] = False
    basis["forecast_model"] = "fixed_ols_linear_trend"
    basis["model_selection_performed"] = False
    assessment["assessment_basis"] = basis

    # If the main forecast is not completed, the risk rules cannot be computed
    # on a valid monthly sequence. Report not_applicable honestly.
    if forecast_status != "completed" or not monthly_sequence:
        assessment["status"] = "not_applicable"
        assessment["not_applicable_reason"] = (
            "主预测未完成（{}），无法基于月度聚合序列计算预测适用性风险。"
        ).format(forecast_status if forecast_status else "no_monthly_sequence")
        assessment["overall_interpretation"] = "reference_only_insufficient_evidence"
        assessment["signals"] = []
        assessment["fixed_model_boundary"] = (
            "风险信号不改变固定 OLS 预测，且未选择另一模型。"
        )
        assessment["limitations"] = [
            "风险评估仅基于本次运行已得到的月度聚合序列，未重新读取整表 CSV。",
            "风险信号只说明何时需要人工复核，不构成已证明的季节性、已确认的结构突变或业务结论。",
            "未来预测仍是固定 OLS 统计外推，必须结合业务事件人工复核。",
        ]
        return assessment

    # Compute the three risk rules
    rule_a = _assess_rule_a_rolling_baseline(rolling_result)
    rule_b = _assess_rule_b_repeating_monthly_pattern(monthly_sequence)
    rule_c = _assess_rule_c_recent_pattern_change(monthly_sequence, holdout_periods)

    signals = [rule_a, rule_b, rule_c]

    # Overall interpretation merge rules:
    # 1. Any signal -> manual_review_required
    # 2. No signal but rolling evidence insufficient -> reference_only_insufficient_evidence
    # 3. No signal and rolling evidence sufficient -> reference_only
    any_signal = any(s["status"] == "signal" for s in signals)
    rolling_insufficient = (
        rule_a["status"] == "insufficient_evidence"
        or rolling_result.get("status") == "not_applicable_insufficient_rolling_windows"
    )

    if any_signal:
        overall = "manual_review_required"
    elif rolling_insufficient:
        overall = "reference_only_insufficient_evidence"
    else:
        overall = "reference_only"

    assessment["status"] = "completed"
    assessment["overall_interpretation"] = overall
    assessment["signals"] = signals
    assessment["fixed_model_boundary"] = (
        "风险信号不改变固定 OLS 预测，且未选择另一模型。"
        "model_selection_performed 始终为 false；风险信号不触发任何自动选模、"
        "模型回退、预测值覆盖或预测中断。"
    )
    assessment["limitations"] = [
        "风险评估仅基于本次运行已得到的月度聚合序列，未重新读取整表 CSV。",
        "风险信号只说明何时需要人工复核，不构成已证明的季节性、已确认的结构突变或业务结论。",
        "未来预测仍是固定 OLS 统计外推，必须结合业务事件人工复核。",
        "重复月度模式候选不是正式季节性检验；近期模式变化候选不是结构突变原因诊断。",
    ]
    return assessment


def _fit_ols_linear_trend(month_indices, month_values):
    """Fit fixed OLS linear trend: value = intercept + slope * month_index.

    Returns (intercept, slope). If fewer than 2 points or zero variance in
    month_index, returns (mean_y, 0.0) as a degenerate flat fit.
    """
    n = len(month_indices)
    if n < 2:
        if n == 1:
            return month_values[0], 0.0
        return 0.0, 0.0
    mean_x = sum(month_indices) / n
    mean_y = sum(month_values) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(month_indices, month_values))
    den = sum((x - mean_x) ** 2 for x in month_indices)
    if den > 0:
        slope = num / den
        intercept = mean_y - slope * mean_x
        return intercept, slope
    return mean_y, 0.0


def _run_rolling_validation(monthly_sequence, holdout_periods):
    """Run expanding-window rolling time validation on a continuous monthly sequence.

    monthly_sequence: list of (month_str, value) sorted ascending by month.
    holdout_periods: H = --forecast-holdout-periods.

    Builds expanding training windows of length 12, 15, 18, ... from the first
    historical month. Each window is followed by a full H-month holdout. Only
    complete holdouts (training_len + H <= total) are included. Each window
    independently refits the fixed OLS linear trend and uses the last training
    month for the naive baseline. Holdout actuals never participate in fitting.

    Returns a dict:
      {
        "status": "completed" | "not_applicable_insufficient_rolling_windows",
        "reason": str,
        "rolling_step_months": 3,
        "window_count": int,
        "windows": [ {fold_id, training_start_month, training_end_month,
                      holdout_start_month, holdout_end_month,
                      linear_mae, linear_rmse, naive_mae, naive_rmse,
                      linear_mape, naive_mape, mape_status} ],
        "cross_window_summary": {linear_mae, linear_rmse, naive_mae, naive_rmse,
                                 linear_mape, naive_mape, mape_status},
        "relative_comparison": "linear_lower_mae_than_naive" | ...,
        "detail_rows": [ {fold_id, training_start_month, training_end_month,
                          holdout_start_month, holdout_end_month, evaluation_month,
                          actual_value, linear_trend_prediction,
                          naive_last_train_value_prediction,
                          linear_absolute_error, naive_absolute_error,
                          status, notes} ],
      }
    """
    n_total = len(monthly_sequence)
    windows = []
    detail_rows = []

    # Build complete windows: training length L = 12, 15, 18, ... while L + H <= N
    L = ROLLING_MIN_TRAINING_MONTHS
    fold_id = 1
    while L + holdout_periods <= n_total:
        train_months = monthly_sequence[:L]
        holdout_months = monthly_sequence[L:L + holdout_periods]
        if len(holdout_months) < holdout_periods:
            break  # incomplete holdout — not included

        train_indices = list(range(L))
        train_values = [v for _, v in train_months]
        intercept, slope = _fit_ols_linear_trend(train_indices, train_values)
        last_train_value = train_values[-1]

        holdout_actuals = [v for _, v in holdout_months]
        holdout_linear_preds = []
        holdout_naive_preds = []
        for i in range(holdout_periods):
            idx = L + i
            holdout_linear_preds.append(intercept + slope * idx)
            holdout_naive_preds.append(last_train_value)

        linear_errors = [abs(a - p) for a, p in zip(holdout_actuals, holdout_linear_preds)]
        naive_errors = [abs(a - p) for a, p in zip(holdout_actuals, holdout_naive_preds)]
        linear_mae = sum(linear_errors) / len(linear_errors)
        linear_rmse = (sum(e ** 2 for e in linear_errors) / len(linear_errors)) ** 0.5
        naive_mae = sum(naive_errors) / len(naive_errors)
        naive_rmse = (sum(e ** 2 for e in naive_errors) / len(naive_errors)) ** 0.5

        # MAPE only when all holdout actuals are non-zero
        mape_status = "completed"
        linear_mape = None
        naive_mape = None
        if all(a != 0 for a in holdout_actuals):
            linear_mape = sum(abs(a - p) / abs(a) for a, p in zip(holdout_actuals, holdout_linear_preds)) / len(holdout_actuals) * 100
            naive_mape = sum(abs(a - p) / abs(a) for a, p in zip(holdout_actuals, holdout_naive_preds)) / len(holdout_actuals) * 100
        else:
            mape_status = "not_applicable_zero_actual"

        windows.append({
            "fold_id": fold_id,
            "training_start_month": train_months[0][0],
            "training_end_month": train_months[-1][0],
            "holdout_start_month": holdout_months[0][0],
            "holdout_end_month": holdout_months[-1][0],
            "linear_mae": round(linear_mae, 4),
            "linear_rmse": round(linear_rmse, 4),
            "naive_mae": round(naive_mae, 4),
            "naive_rmse": round(naive_rmse, 4),
            "linear_mape": round(linear_mape, 4) if linear_mape is not None else None,
            "naive_mape": round(naive_mape, 4) if naive_mape is not None else None,
            "mape_status": mape_status,
        })

        # Detail rows for each holdout month in this window.
        # v1.8.1 (UP-012-FIX): status is finalized AFTER window_count is known.
        # When window_count < 2, each detail row is a real single-window
        # diagnostic but must be marked not_applicable_insufficient_rolling_windows
        # (never completed) so it is not mistaken for completed multi-window
        # rolling validation. The per-row status/notes are set below.
        for i in range(holdout_periods):
            month_str, actual = holdout_months[i]
            detail_rows.append({
                "fold_id": fold_id,
                "training_start_month": train_months[0][0],
                "training_end_month": train_months[-1][0],
                "holdout_start_month": holdout_months[0][0],
                "holdout_end_month": holdout_months[-1][0],
                "evaluation_month": month_str,
                "actual_value": round(actual, 4),
                "linear_trend_prediction": round(holdout_linear_preds[i], 4),
                "naive_last_train_value_prediction": round(holdout_naive_preds[i], 4),
                "linear_absolute_error": round(linear_errors[i], 4),
                "naive_absolute_error": round(naive_errors[i], 4),
                "status": "completed",
                "notes": "",
            })

        fold_id += 1
        L += ROLLING_STEP_MONTHS

    window_count = len(windows)
    if window_count < ROLLING_MIN_COMPLETE_WINDOWS:
        reason = (
            "完整滚动窗口数不足 {} 个（实际 {} 个）。需要至少 {} 个训练月 + {} 个留出月，"
            "且训练长度按 {} 个月步长扩展。当前连续月份数 {} 不足以形成至少 2 个完整窗口。"
        ).format(ROLLING_MIN_COMPLETE_WINDOWS, window_count,
                 ROLLING_MIN_TRAINING_MONTHS, holdout_periods,
                 ROLLING_STEP_MONTHS, n_total)
        # v1.8.1 (UP-012-FIX): When fewer than 2 complete windows exist, the
        # real single-window diagnostic detail rows are KEPT (actual values,
        # OLS predictions, naive predictions, absolute errors are genuine
        # computed evidence) but each row must be explicitly marked as
        # not_applicable_insufficient_rolling_windows — never completed — so it
        # is not mistaken for completed multi-window rolling validation. Each
        # row's notes state the three required Chinese semantics.
        if window_count == 1:
            for row in detail_rows:
                row["status"] = "not_applicable_insufficient_rolling_windows"
                row["notes"] = (
                    "真实单窗口诊断明细：本行是唯一完整窗口的留出月实际计算证据"
                    "（实际值、OLS 预测、朴素预测与绝对误差均为真实计算）。"
                    "完整窗口数不足 2 个，因此多窗口滚动验证不适用；"
                    "本明细不得用于跨窗口稳定性结论或模型选择。"
                )
        # window_count == 0: detail_rows is empty; the caller writes a single
        # stable-schema not_applicable placeholder row (never completed).
        return {
            "status": "not_applicable_insufficient_rolling_windows",
            "reason": reason,
            "rolling_step_months": ROLLING_STEP_MONTHS,
            "window_count": window_count,
            "windows": windows,
            "cross_window_summary": {},
            "relative_comparison": "not_applicable_insufficient_rolling_windows",
            "detail_rows": detail_rows,
        }

    # Cross-window aggregate metrics (stability comparison only, not CI)
    def _agg(metric_key):
        vals = [w[metric_key] for w in windows if w.get(metric_key) is not None]
        return round(sum(vals) / len(vals), 4) if vals else None

    cross = {
        "linear_mae": _agg("linear_mae"),
        "linear_rmse": _agg("linear_rmse"),
        "naive_mae": _agg("naive_mae"),
        "naive_rmse": _agg("naive_rmse"),
        "linear_mape": _agg("linear_mape"),
        "naive_mape": _agg("naive_mape"),
    }
    # MAPE status: completed only if every window had a completed MAPE
    if all(w["mape_status"] == "completed" for w in windows):
        cross["mape_status"] = "completed"
    else:
        cross["mape_status"] = "not_applicable_zero_actual"
        cross["mape_not_applicable_reason"] = "至少一个窗口的留出期实际值包含 0，无法计算跨窗口 MAPE"

    # Relative comparison fact label (stability comparison only, NOT model selection)
    if cross["linear_mae"] is not None and cross["naive_mae"] is not None:
        if abs(cross["linear_mae"] - cross["naive_mae"]) < 1e-9:
            relative_comparison = "linear_equal_mae_to_naive"
        elif cross["linear_mae"] < cross["naive_mae"]:
            relative_comparison = "linear_lower_mae_than_naive"
        else:
            relative_comparison = "linear_higher_mae_than_naive"
    else:
        relative_comparison = "not_applicable_insufficient_rolling_windows"

    return {
        "status": "completed",
        "reason": "",
        "rolling_step_months": ROLLING_STEP_MONTHS,
        "window_count": window_count,
        "windows": windows,
        "cross_window_summary": cross,
        "relative_comparison": relative_comparison,
        "detail_rows": detail_rows,
    }


def _run_bigdata_forecast(output_dir_path, generated_files, date_fields, numeric_fields,
                           monthly_agg, forecast_field, date_field_param,
                           forecast_horizon, forecast_holdout_periods,
                           input_sha256, skill_version, upgrade_id, all_columns=None):
    """Run big data forecast mode: build monthly sequence, backtest, predict, write 4 files.

    all_columns: optional iterable of all column names in the source CSV. Used to
    distinguish a forecast field that does not exist (not_applicable_field_not_found)
    from a field that exists but is not numeric (not_applicable_field_not_numeric).

    v1.9.1 (UP-013-FIX): input_sha256 is the plain string already computed once in
    the bigdata main flow. This function never re-reads the input file and never
    calls _compute_file_sha256; the same hash string is reused across config,
    reliability, risk assessment, and metadata.

    Returns list of generated file paths.
    """
    forecast_files = []

    # Normalize all_columns to a set for membership checks
    all_columns_set = set(all_columns) if all_columns is not None else set()

    # Determine date field
    resolved_date_field = None
    if date_field_param:
        if date_field_param in date_fields:
            resolved_date_field = date_field_param
        else:
            resolved_date_field = None  # field not found
    elif len(date_fields) == 1:
        resolved_date_field = list(date_fields)[0]
    else:
        resolved_date_field = None  # 0 or 2+ date fields

    # Determine forecast field
    resolved_forecast_field = forecast_field if forecast_field in numeric_fields else None

    # Build monthly sequence from chunked aggregation
    monthly_sequence = []  # list of (month_str, sum_value)
    if resolved_date_field and resolved_date_field in monthly_agg and resolved_forecast_field:
        sorted_months = sorted(monthly_agg[resolved_date_field].keys())
        for month_key in sorted_months:
            mdata = monthly_agg[resolved_date_field][month_key]
            if resolved_forecast_field in mdata.get("numeric_sums", {}):
                monthly_sequence.append((month_key, mdata["numeric_sums"][resolved_forecast_field]))

    # Determine forecast status
    status = "completed"
    not_applicable_reason = ""

    if not resolved_date_field:
        if date_field_param and date_field_param not in date_fields:
            status = "not_applicable_field_not_found"
            not_applicable_reason = "指定的日期字段 '{}' 在数据中不存在".format(date_field_param)
        elif len(date_fields) == 0:
            status = "not_applicable_no_date_field"
            not_applicable_reason = "未检测到可解析日期字段，无法生成月度趋势预测"
        else:
            status = "not_applicable_no_date_field"
            not_applicable_reason = "检测到 {} 个日期字段，无法自动确定。请使用 --date-field 指定。".format(len(date_fields))
    elif not resolved_forecast_field:
        # v1.7.1 (UP-011-FIX): Distinguish field-not-found from field-not-numeric.
        if forecast_field not in all_columns_set:
            status = "not_applicable_field_not_found"
            not_applicable_reason = "预测字段 '{}' 在数据中不存在".format(forecast_field)
        else:
            status = "not_applicable_field_not_numeric"
            not_applicable_reason = "预测字段 '{}' 存在但不可解析为数值".format(forecast_field)
    elif len(monthly_sequence) < 12 + forecast_holdout_periods:
        status = "not_applicable_insufficient_months"
        not_applicable_reason = "可用连续月份不足。需要至少 12 个训练月和 {} 个留出月（共 {} 月），实际只有 {} 月。".format(
            forecast_holdout_periods, 12 + forecast_holdout_periods, len(monthly_sequence))
    else:
        # Check continuity
        missing_months = []
        if len(monthly_sequence) >= 2:
            for i in range(1, len(monthly_sequence)):
                prev = datetime.strptime(monthly_sequence[i-1][0], "%Y-%m")
                curr = datetime.strptime(monthly_sequence[i][0], "%Y-%m")
                expected_next = prev.replace(month=prev.month + 1) if prev.month < 12 else prev.replace(year=prev.year + 1, month=1)
                if curr != expected_next:
                    missing_months.append(expected_next.strftime("%Y-%m"))
        if missing_months:
            status = "not_applicable_missing_months"
            not_applicable_reason = "月份序列不连续，缺少月份: {}".format(", ".join(sorted(set(missing_months))))

    # Check for valid numeric data
    if status == "completed":
        all_values = [v for _, v in monthly_sequence]
        if not all_values or all(v == 0 for v in all_values):
            status = "not_applicable_no_valid_data"
            not_applicable_reason = "预测字段无有效数值或所有值均为 0"

    # Compute time split indices
    training_months = []
    holdout_months = []
    future_months = []
    linear_intercept = None
    linear_slope = None
    backtest_metrics = {}
    naive_metrics = {}

    if status == "completed":
        n_total = len(monthly_sequence)
        n_train = n_total - forecast_holdout_periods
        training_months = monthly_sequence[:n_train]
        holdout_months = monthly_sequence[n_train:]

        # Backtest: fit linear trend on training only
        train_indices = list(range(len(training_months)))
        train_values = [v for _, v in training_months]
        n_train_actual = len(train_indices)
        if n_train_actual >= 2:
            mean_x = sum(train_indices) / n_train_actual
            mean_y = sum(train_values) / n_train_actual
            num = sum((x - mean_x) * (y - mean_y) for x, y in zip(train_indices, train_values))
            den = sum((x - mean_x) ** 2 for x in train_indices)
            if den > 0:
                linear_slope = num / den
                linear_intercept = mean_y - linear_slope * mean_x
            else:
                linear_slope = 0.0
                linear_intercept = mean_y

        # Naive baseline: last training month value
        last_train_value = training_months[-1][1] if training_months else 0

        # Compute backtest predictions
        holdout_actuals = [v for _, v in holdout_months]
        holdout_linear_preds = []
        holdout_naive_preds = []
        if linear_slope is not None and linear_intercept is not None:
            for i in range(len(holdout_months)):
                idx = n_train_actual + i
                holdout_linear_preds.append(linear_intercept + linear_slope * idx)
                holdout_naive_preds.append(last_train_value)

        # Compute metrics
        if holdout_actuals and holdout_linear_preds:
            linear_errors = [abs(a - p) for a, p in zip(holdout_actuals, holdout_linear_preds)]
            naive_errors = [abs(a - p) for a, p in zip(holdout_actuals, holdout_naive_preds)]
            linear_mae = sum(linear_errors) / len(linear_errors)
            linear_rmse = (sum(e**2 for e in linear_errors) / len(linear_errors)) ** 0.5
            naive_mae = sum(naive_errors) / len(naive_errors)
            naive_rmse = (sum(e**2 for e in naive_errors) / len(naive_errors)) ** 0.5
            backtest_metrics = {
                "linear_trend_mae": round(linear_mae, 4),
                "linear_trend_rmse": round(linear_rmse, 4),
                "naive_baseline_mae": round(naive_mae, 4),
                "naive_baseline_rmse": round(naive_rmse, 4),
            }
            naive_metrics = {
                "mae": round(naive_mae, 4),
                "rmse": round(naive_rmse, 4),
            }
            # MAPE: only if all actuals are non-zero
            if all(a != 0 for a in holdout_actuals):
                linear_mape = sum(abs(a - p) / abs(a) for a, p in zip(holdout_actuals, holdout_linear_preds)) / len(holdout_actuals) * 100
                naive_mape = sum(abs(a - p) / abs(a) for a, p in zip(holdout_actuals, holdout_naive_preds)) / len(holdout_actuals) * 100
                backtest_metrics["linear_trend_mape"] = round(linear_mape, 4)
                backtest_metrics["naive_baseline_mape"] = round(naive_mape, 4)
            else:
                backtest_metrics["linear_trend_mape"] = "not_applicable_zero_actual"
                backtest_metrics["naive_baseline_mape"] = "not_applicable_zero_actual"
                backtest_metrics["mape_not_applicable_reason"] = "留出期实际值包含 0，无法计算 MAPE"

        # Future forecast: refit on all observed history
        all_indices = list(range(len(monthly_sequence)))
        all_values = [v for _, v in monthly_sequence]
        n_all = len(all_indices)
        if n_all >= 2:
            mean_x_all = sum(all_indices) / n_all
            mean_y_all = sum(all_values) / n_all
            num_all = sum((x - mean_x_all) * (y - mean_y_all) for x, y in zip(all_indices, all_values))
            den_all = sum((x - mean_x_all) ** 2 for x in all_indices)
            if den_all > 0:
                future_slope = num_all / den_all
                future_intercept = mean_y_all - future_slope * mean_x_all
            else:
                future_slope = 0.0
                future_intercept = mean_y_all
        else:
            future_slope = 0.0
            future_intercept = 0.0

        for i in range(1, forecast_horizon + 1):
            future_idx = n_all + i - 1
            future_val = future_intercept + future_slope * future_idx
            # Compute future month string
            last_month = datetime.strptime(monthly_sequence[-1][0], "%Y-%m")
            future_month = last_month.replace(month=last_month.month + i) if last_month.month + i <= 12 else last_month.replace(year=last_month.year + 1, month=last_month.month + i - 12)
            future_months.append((future_month.strftime("%Y-%m"), round(future_val, 4)))

    # v1.8.0 (UP-012): Expanding-window rolling time validation.
    # Only runs when the main forecast successfully entered the flow
    # (status == "completed"). Otherwise the two rolling files are written as
    # stable-schema placeholders with not_applicable_insufficient_rolling_windows.
    rolling_result = None
    if status == "completed":
        rolling_result = _run_rolling_validation(monthly_sequence, forecast_holdout_periods)
    else:
        rolling_result = {
            "status": "not_applicable_insufficient_rolling_windows",
            "reason": "主预测未完成（{}），无法构建扩展窗口滚动验证。".format(status),
            "rolling_step_months": ROLLING_STEP_MONTHS,
            "window_count": 0,
            "windows": [],
            "cross_window_summary": {},
            "relative_comparison": "not_applicable_insufficient_rolling_windows",
            "detail_rows": [],
        }

    rolling_status = rolling_result["status"]
    rolling_reason = rolling_result["reason"]
    rolling_window_count = rolling_result["window_count"]
    rolling_windows = rolling_result["windows"]
    rolling_cross = rolling_result["cross_window_summary"]
    rolling_relative = rolling_result["relative_comparison"]
    rolling_detail_rows = rolling_result["detail_rows"]

    # Write bigdata_forecast_config.json
    config = OrderedDict()
    config["skill_version"] = skill_version
    config["upgrade_id"] = upgrade_id
    config["input_sha256"] = input_sha256
    config["date_field"] = resolved_date_field if resolved_date_field else None
    config["forecast_field"] = resolved_forecast_field if resolved_forecast_field else forecast_field
    config["monthly_history_range"] = [monthly_sequence[0][0], monthly_sequence[-1][0]] if monthly_sequence else None
    config["continuous_month_count"] = len(monthly_sequence)
    config["training_months"] = len(training_months)
    config["holdout_months"] = len(holdout_months)
    config["future_forecast_months"] = len(future_months)
    config["forecast_horizon"] = forecast_horizon
    config["holdout_periods"] = forecast_holdout_periods
    config["model_name"] = "ordinary_least_squares_linear_trend"
    config["backtest_fit_scope"] = "training_periods_only"
    config["future_forecast_fit_scope"] = "all_observed_history_after_backtest"
    config["status"] = status
    config["not_applicable_reason"] = not_applicable_reason
    config["linear_model_intercept"] = round(linear_intercept, 6) if linear_intercept is not None else None
    config["linear_model_slope"] = round(linear_slope, 6) if linear_slope is not None else None
    config["backtest_metrics"] = backtest_metrics
    # v1.8.0 (UP-012): Rolling validation metadata in config.
    config["rolling_validation_status"] = rolling_status
    config["rolling_validation_reason"] = rolling_reason
    config["rolling_step_months"] = ROLLING_STEP_MONTHS
    config["rolling_window_count"] = rolling_window_count
    config["rolling_relative_comparison"] = rolling_relative
    config["rolling_cross_window_summary"] = rolling_cross
    config["model_selection_performed"] = False
    config_path = output_dir_path / "bigdata_forecast_config.json"
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    forecast_files.append(str(config_path))

    # Write bigdata_forecast_backtest.csv
    backtest_rows = []
    for i, (month, actual) in enumerate(monthly_sequence):
        row = OrderedDict()
        row["month"] = month
        row["actual_value"] = round(actual, 4)
        if i < len(training_months):
            row["split"] = "training"
            row["linear_trend_prediction"] = ""
            row["naive_last_train_value_prediction"] = ""
            row["linear_absolute_error"] = ""
            row["naive_absolute_error"] = ""
        else:
            holdout_idx = i - len(training_months)
            row["split"] = "holdout"
            if status == "completed" and holdout_idx < len(holdout_linear_preds):
                lp = holdout_linear_preds[holdout_idx]
                np_val = holdout_naive_preds[holdout_idx]
                row["linear_trend_prediction"] = round(lp, 4)
                row["naive_last_train_value_prediction"] = round(np_val, 4)
                row["linear_absolute_error"] = round(abs(actual - lp), 4)
                row["naive_absolute_error"] = round(abs(actual - np_val), 4)
            else:
                row["linear_trend_prediction"] = ""
                row["naive_last_train_value_prediction"] = ""
                row["linear_absolute_error"] = ""
                row["naive_absolute_error"] = ""
        row["status"] = status
        row["notes"] = not_applicable_reason if status != "completed" else ""
        backtest_rows.append(row)

    backtest_path = output_dir_path / "bigdata_forecast_backtest.csv"
    backtest_fieldnames = ["month", "actual_value", "linear_trend_prediction",
                           "naive_last_train_value_prediction", "split",
                           "linear_absolute_error", "naive_absolute_error",
                           "status", "notes"]
    with open(backtest_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=backtest_fieldnames)
        writer.writeheader()
        for row in backtest_rows:
            writer.writerow(row)
    forecast_files.append(str(backtest_path))

    # v1.8.0 (UP-012): Write bigdata_forecast_rolling_backtest.csv
    # Only outputs holdout-month detail rows for each rolling window. Does NOT
    # fabricate training-period predictions. When rolling validation is not
    # applicable, writes a single stable-schema placeholder row.
    rolling_bt_path = output_dir_path / "bigdata_forecast_rolling_backtest.csv"
    rolling_bt_fieldnames = [
        "fold_id", "training_start_month", "training_end_month",
        "holdout_start_month", "holdout_end_month", "evaluation_month",
        "actual_value", "linear_trend_prediction",
        "naive_last_train_value_prediction", "linear_absolute_error",
        "naive_absolute_error", "status", "notes",
    ]
    if rolling_detail_rows:
        rolling_bt_rows = rolling_detail_rows
    else:
        rolling_bt_rows = [{
            "fold_id": "",
            "training_start_month": "",
            "training_end_month": "",
            "holdout_start_month": "",
            "holdout_end_month": "",
            "evaluation_month": "",
            "actual_value": "",
            "linear_trend_prediction": "",
            "naive_last_train_value_prediction": "",
            "linear_absolute_error": "",
            "naive_absolute_error": "",
            "status": rolling_status,
            "notes": rolling_reason,
        }]
    with open(rolling_bt_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rolling_bt_fieldnames)
        writer.writeheader()
        for row in rolling_bt_rows:
            writer.writerow(row)
    forecast_files.append(str(rolling_bt_path))

    # v1.8.0 (UP-012): Write bigdata_forecast_reliability.json
    reliability = OrderedDict()
    reliability["skill_version"] = skill_version
    reliability["upgrade_id"] = upgrade_id
    reliability["input_sha256"] = input_sha256
    reliability["date_field"] = resolved_date_field if resolved_date_field else None
    reliability["forecast_field"] = resolved_forecast_field if resolved_forecast_field else forecast_field
    reliability["rolling_validation_status"] = rolling_status
    reliability["rolling_validation_reason"] = rolling_reason
    reliability["rolling_step_months"] = ROLLING_STEP_MONTHS
    reliability["rolling_window_count"] = rolling_window_count
    reliability["rolling_windows"] = rolling_windows
    reliability["cross_window_summary"] = rolling_cross
    reliability["relative_comparison"] = rolling_relative
    reliability["future_forecast_model"] = "ordinary_least_squares_linear_trend"
    reliability["model_selection_performed"] = False
    # v1.8.1 (UP-012-FIX): When fewer than 2 complete windows exist, the
    # interpretation boundary must explicitly state that the single-window
    # diagnostic does NOT constitute a multi-window stability conclusion and
    # must not be used for model selection.
    if rolling_status == "not_applicable_insufficient_rolling_windows":
        reliability["interpretation_boundary"] = (
            "滚动验证状态为 not_applicable_insufficient_rolling_windows：完整滚动窗口数不足 2 个，"
            "因此多窗口滚动验证不适用。rolling_backtest 中保留的明细是真实单窗口诊断证据"
            "（实际值、OLS 预测、朴素预测与绝对误差均为实际计算），但它不构成多窗口稳定性结论，"
            "不得用于跨窗口稳定性比较或模型选择。滚动验证不自动选择或切换模型，"
            "不构成置信区间、因果结论或经营承诺。"
        )
    else:
        reliability["interpretation_boundary"] = (
            "滚动验证用于比较模型在多个扩展窗口上的稳定性，不自动选择或切换模型，"
            "不构成置信区间、因果结论或经营承诺。跨窗口汇总指标仅用于稳定性比较，"
            "因步长 3 与留出期 H 可能重叠，不是独立样本的置信区间。"
        )
    reliability_path = output_dir_path / "bigdata_forecast_reliability.json"
    with open(reliability_path, "w", encoding="utf-8") as f:
        json.dump(reliability, f, ensure_ascii=False, indent=2)
    forecast_files.append(str(reliability_path))

    # v1.9.0 (UP-013): Forecast applicability risk assessment.
    # Computed only inside the bigdata forecast flow, reusing the already
    # computed monthly_sequence and rolling_result. It never re-reads the full
    # CSV, never keeps raw rows in memory, and never changes the fixed OLS
    # forecast values, training method, or model-selection behavior.
    risk_assessment = _compute_risk_assessment(
        monthly_sequence=monthly_sequence,
        holdout_periods=forecast_holdout_periods,
        rolling_result=rolling_result,
        forecast_status=status,
        not_applicable_reason=not_applicable_reason,
        skill_version=skill_version,
        upgrade_id=upgrade_id,
        input_sha256=input_sha256,
        resolved_date_field=resolved_date_field,
        resolved_forecast_field=resolved_forecast_field,
        forecast_field=forecast_field,
    )
    risk_path = output_dir_path / "bigdata_forecast_risk_assessment.json"
    with open(risk_path, "w", encoding="utf-8") as f:
        json.dump(risk_assessment, f, ensure_ascii=False, indent=2)
    forecast_files.append(str(risk_path))

    # v1.9.0 (UP-013): Traceability — config and reliability reference the risk
    # assessment file name, overall interpretation, and per-rule statuses. This
    # does NOT overwrite the existing backtest/rolling semantics.
    risk_overall = risk_assessment.get("overall_interpretation", "")
    risk_rule_statuses = {
        s.get("code", ""): s.get("status", "") for s in risk_assessment.get("signals", [])
    }
    config["risk_assessment_file"] = "bigdata_forecast_risk_assessment.json"
    config["risk_overall_interpretation"] = risk_overall
    config["risk_rule_statuses"] = risk_rule_statuses
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    reliability["risk_assessment_file"] = "bigdata_forecast_risk_assessment.json"
    reliability["risk_overall_interpretation"] = risk_overall
    reliability["risk_rule_statuses"] = risk_rule_statuses
    with open(reliability_path, "w", encoding="utf-8") as f:
        json.dump(reliability, f, ensure_ascii=False, indent=2)

    # Write bigdata_forecast_predictions.csv
    pred_rows = []
    if status == "completed" and future_months:
        for fm, fv in future_months:
            pred_rows.append({
                "future_month": fm,
                "forecast_value": round(fv, 4),
                "model_name": "ordinary_least_squares_linear_trend",
                "fit_scope": "all_observed_history_after_backtest",
                "status": "completed",
                "notes": "统计外推基线，不构成因果结论、经营承诺或行动建议",
            })
    else:
        pred_rows.append({
            "future_month": "",
            "forecast_value": "",
            "model_name": "",
            "fit_scope": "",
            "status": status,
            "notes": not_applicable_reason,
        })

    pred_path = output_dir_path / "bigdata_forecast_predictions.csv"
    pred_fieldnames = ["future_month", "forecast_value", "model_name", "fit_scope", "status", "notes"]
    with open(pred_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=pred_fieldnames)
        writer.writeheader()
        for row in pred_rows:
            writer.writerow(row)
    forecast_files.append(str(pred_path))

    # Write bigdata_forecast_report.md
    report_lines = []
    report_lines.append("# 大数据月度趋势预测报告\n")
    report_lines.append("**版本**: v{} ({})".format(skill_version, upgrade_id))
    report_lines.append("**模式**: bigdata_analyst + forecast\n")
    report_lines.append("## 时间切分\n")
    if status == "completed":
        report_lines.append("- 日期字段: {}".format(resolved_date_field))
        report_lines.append("- 预测字段: {}".format(resolved_forecast_field))
        report_lines.append("- 历史月份范围: {} 至 {}".format(monthly_sequence[0][0], monthly_sequence[-1][0]))
        report_lines.append("- 连续月份数: {}".format(len(monthly_sequence)))
        report_lines.append("- 训练月份: {} 个月 (前 {} 个月)".format(len(training_months), len(training_months)))
        report_lines.append("- 留出月份: {} 个月 (后 {} 个月)".format(len(holdout_months), len(holdout_months)))
        report_lines.append("- 未来预测月份: {} 个月".format(len(future_months)))
        report_lines.append("")
        report_lines.append("## 回测指标\n")
        report_lines.append("### 线性趋势模型 (OLS)\n")
        report_lines.append("- 模型: `monthly_value = intercept + slope × month_index`")
        report_lines.append("- 截距 (intercept): {}".format(round(linear_intercept, 4) if linear_intercept is not None else "N/A"))
        report_lines.append("- 斜率 (slope): {}".format(round(linear_slope, 4) if linear_slope is not None else "N/A"))
        report_lines.append("- 拟合范围: training_periods_only（仅训练期，未使用留出期数据）")
        report_lines.append("- MAE: {}".format(backtest_metrics.get("linear_trend_mae", "N/A")))
        report_lines.append("- RMSE: {}".format(backtest_metrics.get("linear_trend_rmse", "N/A")))
        mape_val = backtest_metrics.get("linear_trend_mape", "N/A")
        if isinstance(mape_val, str) and mape_val.startswith("not_applicable"):
            report_lines.append("- MAPE: {}（留出期实际值包含 0，无法计算）".format(mape_val))
        else:
            report_lines.append("- MAPE: {}%".format(mape_val))
        report_lines.append("")
        report_lines.append("### 朴素基线（最后一个训练月值）\n")
        report_lines.append("- 最后一个训练月值: {}".format(round(last_train_value, 4)))
        report_lines.append("- MAE: {}".format(backtest_metrics.get("naive_baseline_mae", "N/A")))
        report_lines.append("- RMSE: {}".format(backtest_metrics.get("naive_baseline_rmse", "N/A")))
        mape_naive = backtest_metrics.get("naive_baseline_mape", "N/A")
        if isinstance(mape_naive, str) and mape_naive.startswith("not_applicable"):
            report_lines.append("- MAPE: {}（留出期实际值包含 0，无法计算）".format(mape_naive))
        else:
            report_lines.append("- MAPE: {}%".format(mape_naive))
        report_lines.append("")
        report_lines.append("## 未来预测值\n")
        report_lines.append("| 月份 | 预测值 |")
        report_lines.append("|------|--------|")
        for fm, fv in future_months:
            report_lines.append("| {} | {} |".format(fm, round(fv, 4)))
        report_lines.append("")
        report_lines.append("**注意**: 线性外推可能产生负值，这是数学基线而非业务承诺。")
        report_lines.append("")
        # v1.8.0 (UP-012): Rolling validation section
        report_lines.append("## 扩展窗口滚动时间验证\n")
        report_lines.append("- 滚动验证状态: {}".format(rolling_status))
        if rolling_status == "completed":
            report_lines.append("- 滚动步长: {} 个月".format(ROLLING_STEP_MONTHS))
            report_lines.append("- 完整滚动窗口数: {}".format(rolling_window_count))
            report_lines.append("- 训练长度序列: 12, 15, 18, ...（从第一历史月开始扩展）")
            report_lines.append("- 每个窗口留出期长度: {} 个月".format(forecast_holdout_periods))
            report_lines.append("- 每个窗口独立重新拟合固定 OLS，并用该窗口最后训练月生成朴素基线。")
            report_lines.append("- 各窗口留出期实际值未参与模型拟合、特征构造、参数选择或预测。")
            report_lines.append("")
            report_lines.append("### 各窗口指标\n")
            report_lines.append("| fold | 训练期 | 留出期 | 线性MAE | 线性RMSE | 朴素MAE | 朴素RMSE |")
            report_lines.append("|------|--------|--------|---------|----------|---------|----------|")
            for w in rolling_windows:
                report_lines.append("| {} | {} ~ {} | {} ~ {} | {} | {} | {} | {} |".format(
                    w["fold_id"], w["training_start_month"], w["training_end_month"],
                    w["holdout_start_month"], w["holdout_end_month"],
                    w["linear_mae"], w["linear_rmse"], w["naive_mae"], w["naive_rmse"]))
            report_lines.append("")
            report_lines.append("### 跨窗口汇总（仅用于稳定性比较）\n")
            report_lines.append("- 线性 MAE: {}".format(rolling_cross.get("linear_mae", "N/A")))
            report_lines.append("- 线性 RMSE: {}".format(rolling_cross.get("linear_rmse", "N/A")))
            report_lines.append("- 朴素 MAE: {}".format(rolling_cross.get("naive_mae", "N/A")))
            report_lines.append("- 朴素 RMSE: {}".format(rolling_cross.get("naive_rmse", "N/A")))
            mape_cross = rolling_cross.get("linear_mape", "N/A")
            if mape_cross is None:
                report_lines.append("- 线性 MAPE: 不适用（至少一个窗口留出期实际值包含 0）")
            else:
                report_lines.append("- 线性 MAPE: {}%".format(mape_cross))
            report_lines.append("- 相对比较事实标签: {}".format(rolling_relative))
            report_lines.append("")
            report_lines.append("**解释边界**: 因滚动步长 3 与留出期 H 可能重叠，跨窗口汇总指标仅用于稳定性比较，不是独立样本的置信区间。滚动验证不自动选择或切换模型；未来预测始终使用固定 OLS。")
            report_lines.append("")
        else:
            report_lines.append("- 原因: {}".format(rolling_reason))
            report_lines.append("- 主预测的原单一末段回测与未来预测仍照常完成；多窗口滚动验证不适用。")
            # v1.8.1 (UP-012-FIX): Distinguish a real single-window diagnostic
            # (window_count == 1) from no complete window (window_count == 0).
            # A single window is genuine diagnostic evidence but is NOT a
            # multi-window stability validation; never use "滚动验证完成/验证通过/
            # 模型更优" wording here.
            if rolling_window_count == 1:
                report_lines.append("- 完整滚动窗口数: 1（不足 2 个）。")
                report_lines.append("- 存在真实单窗口诊断明细：`bigdata_forecast_rolling_backtest.csv` 中保留了该唯一窗口的留出月实际计算证据（实际值、OLS 预测、朴素预测与绝对误差）。")
                report_lines.append("- 该单窗口诊断不构成多窗口稳定性结论，不得用于跨窗口稳定性比较或模型选择。")
                report_lines.append("- 跨窗口汇总与相对比较不适用（`cross_window_summary` 为空，`relative_comparison` 为 not_applicable_insufficient_rolling_windows）。")
            else:
                report_lines.append("- 完整滚动窗口数: 0。无任何完整窗口，`bigdata_forecast_rolling_backtest.csv` 仅写入一条 not_applicable 占位行。")
            report_lines.append("")
    else:
        report_lines.append("预测状态: {}".format(status))
        report_lines.append("原因: {}".format(not_applicable_reason))
        report_lines.append("")
        report_lines.append("## 扩展窗口滚动时间验证\n")
        report_lines.append("- 滚动验证状态: {}".format(rolling_status))
        report_lines.append("- 原因: {}".format(rolling_reason))
        report_lines.append("")

    # v1.9.0 (UP-013): Forecast applicability risk assessment section.
    report_lines.append("## 预测适用性风险提示\n")
    report_lines.append("- 总体解释: {}".format(risk_assessment.get("overall_interpretation", "")))
    report_lines.append("- 风险评估文件: `bigdata_forecast_risk_assessment.json`")
    report_lines.append("- 评估依据: 仅使用本次运行已得到的月度聚合序列（`monthly_aggregate_only=true`），未重新读取整表 CSV（`source_rows_rescanned=false`）。")
    report_lines.append("- 预测模型: 固定 OLS 线性趋势（`fixed_ols_linear_trend`），`model_selection_performed=false`。")
    report_lines.append("")
    report_lines.append("### 各风险规则状态\n")
    for sig in risk_assessment.get("signals", []):
        report_lines.append("- **{}** ({}): {}".format(
            sig.get("code", ""), sig.get("status", ""), sig.get("plain_language", "")))
        ev = sig.get("evidence", {})
        if ev:
            report_lines.append("  - 证据: {}".format(json.dumps(ev, ensure_ascii=False)))
    report_lines.append("")
    report_lines.append("**固定模型边界声明**: 风险提示不改变固定 OLS 预测，未执行模型选择。")
    report_lines.append("**边界声明**: 结果仅作统计外推参考；存在风险信号时需人工结合业务事件复核。")
    report_lines.append("")

    report_lines.append("## 可用性与限制\n")
    report_lines.append("- 本预测使用分块全量扫描的月度聚合结果，未重新读取整表。")
    report_lines.append("- 回测严格遵守时间切分：留出期实际值未参与模型拟合。")
    report_lines.append("- 朴素基线使用最后一个训练月值作为固定预测，未读取留出期实际值。")
    report_lines.append("- 未来预测使用全部已发生历史数据重新拟合。")
    report_lines.append("- 滚动验证用于比较模型在多个扩展窗口上的稳定性；它不自动选模型、不构成置信区间、不构成因果结论或经营承诺。")
    report_lines.append("")
    report_lines.append("## 不能推出的结论\n")
    report_lines.append("- **统计外推基线，不构成因果结论、经营承诺或行动建议。**")
    report_lines.append("- 本预测未考虑季节性、周期性、外部事件或结构性变化。")
    report_lines.append("- 预测精度基于历史回测，不代表未来实际表现。")
    report_lines.append("- 线性趋势假设未来延续历史模式，实际可能偏离。")
    report_lines.append("")
    report_path = output_dir_path / "bigdata_forecast_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))
    forecast_files.append(str(report_path))

    # v1.7.1 (UP-011-FIX): Return status and reason so the main report can
    # describe the forecast honestly (requested / completed / not_applicable_*).
    # v1.8.0 (UP-012): Also return rolling validation status and reason.
    # v1.9.0 (UP-013): Also return the risk assessment dict.
    return (forecast_files, status, not_applicable_reason,
            rolling_status, rolling_reason, rolling_window_count, risk_assessment)


def _run_bigdata_analyst(file_path, output_dir, chunk_size,
                          forecast_enabled=False, forecast_field=None,
                          date_field=None, forecast_horizon=3,
                          forecast_holdout_periods=6):
    """Run big data analyst mode: resource preflight, chunked full scan, aggregation, trend, report.

    When forecast_enabled=True, additionally performs monthly trend forecasting
    using the chunked full scan's monthly aggregation results.

    This function never loads the full CSV into memory.
    """
    start_time = time.time()
    start_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    file_path_str = str(file_path)
    file_size_bytes = os.path.getsize(file_path_str)
    file_size_mib = round(file_size_bytes / (1024 * 1024), 2)

    # v1.9.1 (UP-013-FIX): Compute the input SHA-256 exactly ONCE per big-data
    # task, using fixed-size streaming reads (at most 64 KiB per iteration), and
    # reuse the same plain string across every big-data / forecast / risk /
    # metadata artifact. This guarantees all products carry an identical input
    # hash without re-reading the (possibly very large) input file multiple times.
    input_sha256 = _compute_file_sha256(file_path_str)
    input_sha256_computation_count = 1
    input_sha256_strategy = (
        "一次流式哈希（固定 64 KiB 分块读取）计算输入文件 SHA-256，"
        "并在全部大数据/预测/风险/元数据产物中复用同一字符串；"
        "该哈希仅作为全任务输入溯源，不参与任何指标或模型计算。"
    )

    # Resource preflight
    preflight = OrderedDict()
    preflight["input_path"] = file_path_str
    preflight["file_size_bytes"] = file_size_bytes
    preflight["file_size_mib"] = file_size_mib
    preflight["strategy"] = "chunked_full_scan"
    preflight["chunk_size"] = chunk_size
    preflight["full_scan"] = True
    preflight["sampling_used"] = False
    preflight["category_tracking_limit"] = BIGDATA_CATEGORY_LIMIT
    preflight["preflight_status"] = "ready"

    # Cumulative statistics
    total_rows = 0
    chunk_count = 0
    col_nonnull = {}
    col_missing = {}
    col_numeric_stats = {}  # field -> {valid_count, sum, min, max, count_for_mean}
    col_categories = {}     # field -> {counts: {val: count}, limited: bool}
    col_inferred_type = {}  # field -> inferred type string
    date_fields = set()
    numeric_fields = set()
    # Monthly aggregation: date_field -> {month_str -> {row_count, numeric_sums: {num_field: sum}}}
    monthly_agg = {}

    # First pass: read header only to infer types
    first_chunk = pd.read_csv(file_path_str, encoding="utf-8", nrows=1000,
                              keep_default_na=False, na_values=[])
    try:
        for col in first_chunk.columns:
            col_nonnull[col] = 0
            col_missing[col] = 0
            col_categories[col] = {"counts": {}, "limited": False}

            # Try numeric parsing FIRST (prevents numeric fields from being misclassified as dates)
            temp_num = pd.to_numeric(first_chunk[col], errors="coerce")
            if temp_num.notna().sum() >= len(temp_num) * 0.5:
                numeric_fields.add(col)
                col_inferred_type[col] = "numeric"
                col_numeric_stats[col] = {"valid_count": 0, "sum": 0.0,
                                           "min": float("inf"), "max": float("-inf"),
                                           "count_for_mean": 0}
                continue

            # Try date parsing using shared helper (v1.6.2: may raise BigdataDateParseError)
            parsed_dates, success_count, total_count, err_msg = _parse_date_series(
                first_chunk[col], field_name=col, stage="first_chunk_type_discrimination"
            )
            if success_count >= total_count * 0.5:
                date_fields.add(col)
                col_inferred_type[col] = "date"
                monthly_agg[col] = {}
                continue

            # Default: categorical
            col_inferred_type[col] = "categorical"
    except BigdataDateParseError as e:
        # v1.6.2: Abort with audit trail — no success products
        preflight["preflight_status"] = "failed"
        preflight["failure_stage"] = e.stage
        preflight["failure_field"] = e.field_name
        preflight["failure_reason"] = str(e)
        # Write only the preflight audit file
        output_dir_path = Path(output_dir) if output_dir else Path.cwd()
        output_dir_path.mkdir(parents=True, exist_ok=True)
        preflight_path = output_dir_path / "bigdata_resource_preflight.json"
        with open(preflight_path, "w", encoding="utf-8") as f:
            json.dump(preflight, f, ensure_ascii=False, indent=2)
        print(str(e), file=sys.stderr)
        raise SystemExit(1)

    # Chunked full scan
    try:
        for chunk in pd.read_csv(file_path_str, encoding="utf-8", chunksize=chunk_size,
                                 keep_default_na=False, na_values=[]):
            chunk_count += 1
            chunk_rows = len(chunk)
            total_rows += chunk_rows

            for col in chunk.columns:
                # Count non-null (non-empty) and missing
                empty_mask = chunk[col].apply(
                    lambda x: isinstance(x, str) and x.strip() == "" or x == "" or x is None
                )
                nonnull_count = chunk_rows - empty_mask.sum()
                col_nonnull[col] += nonnull_count
                col_missing[col] += empty_mask.sum()

                if col in numeric_fields:
                    num_vals = pd.to_numeric(chunk[col], errors="coerce")
                    valid_mask = num_vals.notna()
                    valid_count = valid_mask.sum()
                    if valid_count > 0:
                        s = num_vals[valid_mask].sum()
                        col_numeric_stats[col]["valid_count"] += valid_count
                        col_numeric_stats[col]["sum"] += s
                        col_numeric_stats[col]["min"] = min(col_numeric_stats[col]["min"],
                                                             num_vals[valid_mask].min())
                        col_numeric_stats[col]["max"] = max(col_numeric_stats[col]["max"],
                                                             num_vals[valid_mask].max())
                        col_numeric_stats[col]["count_for_mean"] += valid_count

                elif col in date_fields:
                    # Parse dates in chunk using shared helper (v1.6.2: may raise BigdataDateParseError)
                    dates, _, _, _ = _parse_date_series(
                        chunk[col], field_name=col, stage="chunk_trend_aggregation"
                    )
                    valid_dates = dates.dropna()
                    for dt in valid_dates:
                        month_key = dt.strftime("%Y-%m")
                        if month_key not in monthly_agg[col]:
                            monthly_agg[col][month_key] = {"row_count": 0, "numeric_sums": {}}
                        monthly_agg[col][month_key]["row_count"] += 1

                    # Aggregate numeric fields by month
                    for num_field in numeric_fields:
                        if num_field in chunk.columns:
                            num_vals = pd.to_numeric(chunk[num_field], errors="coerce")
                            for i, dt in enumerate(dates):
                                if pd.notna(dt) and pd.notna(num_vals.iloc[i]):
                                    month_key = dt.strftime("%Y-%m")
                                    if month_key not in monthly_agg[col]:
                                        monthly_agg[col][month_key] = {"row_count": 0, "numeric_sums": {}}
                                    if num_field not in monthly_agg[col][month_key]["numeric_sums"]:
                                        monthly_agg[col][month_key]["numeric_sums"][num_field] = 0.0
                                    monthly_agg[col][month_key]["numeric_sums"][num_field] += float(num_vals.iloc[i])

                else:
                    # Categorical: track top values up to limit
                    cat_info = col_categories[col]
                    if not cat_info["limited"]:
                        for val in chunk[col].dropna():
                            val_str = str(val).strip()
                            if val_str == "" or val_str.lower() in ("nan", "none", "null"):
                                continue
                            if val_str in cat_info["counts"]:
                                cat_info["counts"][val_str] += 1
                            else:
                                if len(cat_info["counts"]) < BIGDATA_CATEGORY_LIMIT:
                                    cat_info["counts"][val_str] = 1
                                else:
                                    cat_info["limited"] = True
                                    cat_info["counts"] = {}
                                    break
    except BigdataDateParseError as e:
        # v1.6.2: Abort with audit trail — no partial monthly trends
        preflight["preflight_status"] = "failed"
        preflight["failure_stage"] = e.stage
        preflight["failure_field"] = e.field_name
        preflight["failure_reason"] = str(e)
        output_dir_path = Path(output_dir) if output_dir else Path.cwd()
        output_dir_path.mkdir(parents=True, exist_ok=True)
        preflight_path = output_dir_path / "bigdata_resource_preflight.json"
        with open(preflight_path, "w", encoding="utf-8") as f:
            json.dump(preflight, f, ensure_ascii=False, indent=2)
        print(str(e), file=sys.stderr)
        raise SystemExit(1)

    # Compute final stats
    processed_rows = total_rows
    elapsed = time.time() - start_time
    end_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Build column profile
    col_profile_rows = []
    for col in first_chunk.columns:
        profile = OrderedDict()
        profile["source_field"] = col
        profile["inferred_type"] = col_inferred_type.get(col, "unknown")
        profile["total_rows"] = total_rows
        profile["non_null_count"] = col_nonnull.get(col, 0)
        profile["missing_count"] = col_missing.get(col, 0)
        profile["missing_rate"] = round(col_missing.get(col, 0) / total_rows, 4) if total_rows > 0 else 0

        if col in numeric_fields:
            ns = col_numeric_stats.get(col, {})
            if ns.get("valid_count", 0) > 0:
                profile["numeric_stats_status"] = "completed"
                profile["numeric_valid_count"] = int(ns["valid_count"])
                profile["numeric_sum"] = round(float(ns["sum"]), 4)
                profile["numeric_min"] = round(float(ns["min"]), 4) if ns["min"] != float("inf") else None
                profile["numeric_max"] = round(float(ns["max"]), 4) if ns["max"] != float("-inf") else None
                profile["numeric_mean"] = round(float(ns["sum"]) / float(ns["count_for_mean"]), 4) if ns["count_for_mean"] > 0 else None
            else:
                profile["numeric_stats_status"] = "not_applicable"
                profile["numeric_valid_count"] = 0
                profile["numeric_sum"] = None
                profile["numeric_min"] = None
                profile["numeric_max"] = None
                profile["numeric_mean"] = None
        else:
            profile["numeric_stats_status"] = "not_applicable_no_numeric_field"

        cat_info = col_categories.get(col, {"counts": {}, "limited": False})
        if cat_info["limited"]:
            profile["categorical_stats_status"] = "not_applicable_high_cardinality"
            profile["categorical_top_n"] = None
            profile["notes"] = "超过 {} 类别追踪上限，未输出不可靠的精确 Top-N".format(BIGDATA_CATEGORY_LIMIT)
        elif col in date_fields or col in numeric_fields:
            profile["categorical_stats_status"] = "not_applicable_non_categorical"
            profile["categorical_top_n"] = None
            profile["notes"] = ""
        else:
            sorted_vals = sorted(cat_info["counts"].items(), key=lambda x: -x[1])[:10]
            profile["categorical_stats_status"] = "completed"
            profile["categorical_top_n"] = [{"value": v, "count": int(c)} for v, c in sorted_vals]
            profile["notes"] = ""

        col_profile_rows.append(profile)

    # Build aggregate summary
    agg_summary = OrderedDict()
    agg_summary["numeric_aggregates"] = []
    for col in numeric_fields:
        ns = col_numeric_stats.get(col, {})
        entry = OrderedDict()
        entry["field"] = col
        if ns.get("valid_count", 0) > 0:
            entry["status"] = "completed"
            entry["valid_count"] = int(ns["valid_count"])
            entry["sum"] = round(float(ns["sum"]), 4)
            entry["min"] = round(float(ns["min"]), 4) if ns["min"] != float("inf") else None
            entry["max"] = round(float(ns["max"]), 4) if ns["max"] != float("-inf") else None
            entry["mean"] = round(float(ns["sum"]) / float(ns["count_for_mean"]), 4) if ns["count_for_mean"] > 0 else None
        else:
            entry["status"] = "not_applicable"
            entry["reason"] = "无有效数值"
        agg_summary["numeric_aggregates"].append(entry)

    if not numeric_fields:
        agg_summary["numeric_aggregates"].append({
            "status": "not_applicable",
            "reason": "未检测到可解析数值字段"
        })

    agg_summary["categorical_summaries"] = []
    for col in first_chunk.columns:
        if col in date_fields or col in numeric_fields:
            continue
        cat_info = col_categories.get(col, {"counts": {}, "limited": False})
        entry = OrderedDict()
        entry["field"] = col
        if cat_info["limited"]:
            entry["status"] = "not_applicable_high_cardinality"
            entry["reason"] = "超过 {} 类别追踪上限，未输出不可靠的精确 Top-N".format(BIGDATA_CATEGORY_LIMIT)
            entry["top_n"] = None
        else:
            sorted_vals = sorted(cat_info["counts"].items(), key=lambda x: -x[1])[:10]
            entry["status"] = "completed"
            entry["top_n"] = [{"value": v, "count": int(c)} for v, c in sorted_vals]
        agg_summary["categorical_summaries"].append(entry)

    if not any(col not in date_fields and col not in numeric_fields for col in first_chunk.columns):
        agg_summary["categorical_summaries"].append({
            "status": "not_applicable",
            "reason": "所有字段均为数值或日期类型"
        })

    # Build time trend
    time_trend_rows = []
    if date_fields:
        for df_col in date_fields:
            if df_col in monthly_agg:
                sorted_months = sorted(monthly_agg[df_col].keys())
                for month_key in sorted_months:
                    mdata = monthly_agg[df_col][month_key]
                    if mdata["numeric_sums"]:
                        for num_field, num_sum in mdata["numeric_sums"].items():
                            time_trend_rows.append({
                                "date_field": df_col,
                                "month": month_key,
                                "row_count": int(mdata["row_count"]),
                                "numeric_field": num_field,
                                "numeric_sum": round(float(num_sum), 4),
                                "status": "completed",
                                "notes": ""
                            })
                    else:
                        time_trend_rows.append({
                            "date_field": df_col,
                            "month": month_key,
                            "row_count": int(mdata["row_count"]),
                            "numeric_field": "N/A",
                            "numeric_sum": None,
                            "status": "completed",
                            "notes": "该月无关联数值字段"
                        })
    else:
        time_trend_rows.append({
            "date_field": "N/A",
            "month": "N/A",
            "row_count": 0,
            "numeric_field": "N/A",
            "numeric_sum": None,
            "status": "not_applicable",
            "notes": "未检测到可解析日期字段，无法生成月度趋势"
        })

    # Write output files
    output_dir_path = Path(output_dir) if output_dir else Path.cwd()
    output_dir_path.mkdir(parents=True, exist_ok=True)

    generated_files = []

    # 1. summary.json
    summary = OrderedDict()
    summary["mode"] = "bigdata_analyst"
    summary["skill_version"] = SKILL_VERSION
    summary["upgrade_id"] = UPGRADE_ID
    summary["source_file"] = file_path_str
    summary["source_file_size_bytes"] = file_size_bytes
    summary["processed_rows"] = processed_rows
    summary["chunk_count"] = chunk_count
    summary["chunk_size"] = chunk_size
    summary["strategy"] = "chunked_full_scan"
    summary["full_scan"] = True
    summary["sampling_used"] = False
    summary["output_files"] = []
    summary_path = output_dir_path / "summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    generated_files.append(str(summary_path))

    # 2. run_metadata.json
    run_meta = OrderedDict()
    run_meta["skill_version"] = SKILL_VERSION
    run_meta["upgrade_id"] = UPGRADE_ID
    run_meta["mode"] = "bigdata_analyst"
    run_meta["source_file"] = file_path_str
    run_meta["source_file_size_bytes"] = file_size_bytes
    run_meta["source_file_sha256"] = input_sha256
    run_meta["rows"] = processed_rows
    run_meta["columns"] = len(first_chunk.columns)
    run_meta["start_time"] = start_time_str
    run_meta["end_time"] = end_time_str
    run_meta["elapsed_seconds"] = round(elapsed, 2)
    run_meta["is_full_scan"] = True
    run_meta["output_directory"] = str(output_dir_path)
    run_meta["generated_file_count"] = 0
    run_meta["generated_files"] = []
    meta_path = output_dir_path / "run_metadata.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(run_meta, f, ensure_ascii=False, indent=2)
    generated_files.append(str(meta_path))

    # 3. bigdata_resource_preflight.json
    preflight_path = output_dir_path / "bigdata_resource_preflight.json"
    with open(preflight_path, "w", encoding="utf-8") as f:
        json.dump(preflight, f, ensure_ascii=False, indent=2)
    generated_files.append(str(preflight_path))

    # 4. bigdata_column_profile.csv
    profile_path = output_dir_path / "bigdata_column_profile.csv"
    with open(profile_path, "w", encoding="utf-8", newline="") as f:
        if col_profile_rows:
            # Use union of all keys across all rows
            all_keys = list(OrderedDict.fromkeys(
                k for row in col_profile_rows for k in row.keys()
            ))
            writer = csv.DictWriter(f, fieldnames=all_keys)
            writer.writeheader()
            for row in col_profile_rows:
                writer.writerow(row)
    generated_files.append(str(profile_path))

    # 5. bigdata_aggregate_summary.json
    agg_path = output_dir_path / "bigdata_aggregate_summary.json"
    with open(agg_path, "w", encoding="utf-8") as f:
        json.dump(agg_summary, f, ensure_ascii=False, indent=2)
    generated_files.append(str(agg_path))

    # 6. bigdata_time_trend.csv
    trend_path = output_dir_path / "bigdata_time_trend.csv"
    trend_fieldnames = ["date_field", "month", "row_count", "numeric_field", "numeric_sum", "status", "notes"]
    with open(trend_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=trend_fieldnames)
        writer.writeheader()
        for row in time_trend_rows:
            writer.writerow(row)
    generated_files.append(str(trend_path))

    # v1.7.0/v1.7.1: Forecast mode — generate 4 additional forecast files.
    # v1.7.1 (UP-011-FIX): Run forecast BEFORE writing the main report so the
    # report can describe the forecast status honestly. The forecast function
    # returns (forecast_files, status, not_applicable_reason).
    # v1.8.0 (UP-012): Also returns rolling validation status, reason, window count.
    # v1.9.0 (UP-013): Also returns the risk assessment dict.
    forecast_status = None
    forecast_reason = ""
    rolling_status = None
    rolling_reason = ""
    rolling_window_count = 0
    risk_assessment = None
    if forecast_enabled:
        (forecast_generated, forecast_status, forecast_reason,
         rolling_status, rolling_reason, rolling_window_count,
         risk_assessment) = _run_bigdata_forecast(
            output_dir_path=output_dir_path,
            generated_files=generated_files,
            date_fields=date_fields,
            numeric_fields=numeric_fields,
            monthly_agg=monthly_agg,
            forecast_field=forecast_field,
            date_field_param=date_field,
            forecast_horizon=forecast_horizon,
            forecast_holdout_periods=forecast_holdout_periods,
            input_sha256=input_sha256,
            skill_version=SKILL_VERSION,
            upgrade_id=UPGRADE_ID,
            all_columns=first_chunk.columns,
        )
        generated_files.extend(forecast_generated)

    # 7. bigdata_analysis_report.md
    report_lines = []
    report_lines.append("# 大数据分析报告\n")
    report_lines.append("**版本**: v{} ({})".format(SKILL_VERSION, UPGRADE_ID))
    report_lines.append("**模式**: bigdata_analyst\n")
    report_lines.append("## 数据规模\n")
    report_lines.append("- 输入文件: {}".format(file_path_str))
    report_lines.append("- 文件大小: {} bytes ({:.2f} MiB)".format(file_size_bytes, file_size_mib))
    report_lines.append("- 总行数: {}".format(processed_rows))
    report_lines.append("- 列数: {}".format(len(first_chunk.columns)))
    report_lines.append("- 处理块数: {}".format(chunk_count))
    report_lines.append("- 块大小: {}".format(chunk_size))
    report_lines.append("- 全量扫描: 是")
    report_lines.append("- 抽样: 否\n")
    report_lines.append("## 已完成的全量工作\n")
    report_lines.append("1. **字段类型推断**: 对每个字段进行了基于样本的类型推断（日期/数值/分类）。")
    report_lines.append("2. **缺失值统计**: 对所有字段进行了全量缺失计数和缺失率计算。")
    report_lines.append("3. **数值聚合**: 对 {} 个可解析数值字段进行了全量求和、最小值、最大值和均值计算。".format(len(numeric_fields)))
    report_lines.append("4. **分类摘要**: 对低基数字段进行了 Top-N 频率统计（上限 {} 类别）。".format(BIGDATA_CATEGORY_LIMIT))
    if date_fields:
        report_lines.append("5. **月度趋势**: 对 {} 个日期字段进行了按月聚合。".format(len(date_fields)))
    else:
        report_lines.append("5. **月度趋势**: 未检测到可解析日期字段，未生成趋势。")
    report_lines.append("")
    report_lines.append("## 时间序列预测\n")
    if not forecast_enabled:
        # v1.7.1 (UP-011-FIX): When --forecast is not passed, state it clearly.
        report_lines.append("- **预测请求**: 未请求预测（未传入 `--forecast`）。")
        report_lines.append("- 如需月度趋势预测，请使用 `--bigdata --forecast --forecast-field <字段>`。")
    else:
        # v1.7.1 (UP-011-FIX): When --forecast is passed, report honestly.
        report_lines.append("- **预测请求**: 已请求（`--forecast` 已传入）。")
        report_lines.append("- **预测状态**: {}".format(forecast_status))
        report_lines.append("- **预测字段**: {}".format(forecast_field))
        if forecast_status == "completed":
            report_lines.append("- **预测结果**: 已完成，详见 `bigdata_forecast_report.md` 与结构化预测文件。")
        else:
            report_lines.append("- **预测结果**: 已尝试但不适用（{}）。".format(forecast_reason))
            report_lines.append("- 预测输出文件仍已生成（稳定 schema），但无 `status=completed` 的未来预测。")
        report_lines.append("- **预测输出文件**: `bigdata_forecast_config.json`、`bigdata_forecast_backtest.csv`、`bigdata_forecast_predictions.csv`、`bigdata_forecast_report.md`、`bigdata_forecast_rolling_backtest.csv`、`bigdata_forecast_reliability.json`、`bigdata_forecast_risk_assessment.json`。")
        report_lines.append("- 预测结果以 `bigdata_forecast_report.md` 和结构化预测文件为准。")
        # v1.8.0 (UP-012): Rolling validation status in main report.
        # v1.8.1 (UP-012-FIX): Distinguish "main forecast completed" from
        # "multi-window rolling validation not applicable". A single window is
        # real diagnostic evidence, NOT a multi-window stability validation.
        report_lines.append("- **滚动验证状态**: {}".format(rolling_status))
        if rolling_status == "completed":
            report_lines.append("- **滚动窗口数**: {}".format(rolling_window_count))
            report_lines.append("- 滚动验证用于比较稳定性，不自动选模型、不构成置信区间、不构成因果结论或经营承诺。")
        else:
            report_lines.append("- **滚动验证原因**: {}".format(rolling_reason))
            if rolling_window_count == 1:
                report_lines.append("- **完整滚动窗口数**: 1（不足 2 个）。存在真实单窗口诊断明细，但它不是多窗口稳定性验证，不得用于跨窗口稳定性结论或模型选择。")
            else:
                report_lines.append("- **完整滚动窗口数**: 0。无任何完整窗口，滚动验证产物仅含 not_applicable 占位。")
        # v1.9.0 (UP-013): Forecast applicability risk assessment in main report.
        if risk_assessment is not None:
            report_lines.append("- **预测适用性风险总体解释**: {}".format(risk_assessment.get("overall_interpretation", "")))
            report_lines.append("- **风险评估文件**: `bigdata_forecast_risk_assessment.json`")
            for sig in risk_assessment.get("signals", []):
                report_lines.append("- **风险规则 {}** ({}): {}".format(
                    sig.get("code", ""), sig.get("status", ""), sig.get("plain_language", "")))
            report_lines.append("- **固定模型边界声明**: 风险提示不改变固定 OLS 预测，未执行模型选择。")
            report_lines.append("- **边界声明**: 结果仅作统计外推参考；存在风险信号时需人工结合业务事件复核。")
    report_lines.append("")
    report_lines.append("## 未计算项目\n")
    report_lines.append("- **精确全局去重数**: 未计算（需要无界内存集合）。")
    report_lines.append("- **重复行检查**: 未执行（需要无界内存集合）。")
    report_lines.append("- **相关性热力图**: 未生成（需要整表计算）。")
    report_lines.append("- **完整分布图/散点图**: 未生成（需要整表计算）。")
    report_lines.append("")
    report_lines.append("## 资源边界\n")
    report_lines.append("- 分类字段最多追踪 {} 个不同取值；超过后降级为 `not_applicable_high_cardinality`。".format(BIGDATA_CATEGORY_LIMIT))
    report_lines.append("- 所有聚合均为分块累计，未加载整表到内存。")
    report_lines.append("- 日期趋势按月聚合，未保存逐行时间序列。")
    report_lines.append("")
    report_lines.append("## 结果解释限制\n")
    report_lines.append("- 本报告为分块全量扫描聚合结果，非抽样估计或推断统计。")
    report_lines.append("- 高基数字段的 Top-N 不可用，不表示该字段无有效分布。")
    report_lines.append("- 缺失率基于原始空值计算，不含文本型缺失标记（如 'NULL', 'N/A'）。")
    report_lines.append("- 数值均值为全量总和/有效计数，未做异常值剔除。")
    report_lines.append("")
    report_path = output_dir_path / "bigdata_analysis_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))
    generated_files.append(str(report_path))

    # 8. bigdata_run_metadata.json
    bd_run_meta_path = output_dir_path / "bigdata_run_metadata.json"
    generated_files.append(str(bd_run_meta_path))
    bd_run_meta = OrderedDict()
    bd_run_meta["skill_version"] = SKILL_VERSION
    bd_run_meta["upgrade_id"] = UPGRADE_ID
    bd_run_meta["input_path"] = file_path_str
    bd_run_meta["input_sha256"] = input_sha256
    # v1.9.1 (UP-013-FIX): Auditable hash provenance. The input SHA-256 is
    # computed exactly once per big-data task (fixed-size streaming read) and
    # reused across all products; it is input provenance only and never feeds
    # any metric or model computation.
    bd_run_meta["input_sha256_computation_count"] = input_sha256_computation_count
    bd_run_meta["input_sha256_strategy"] = input_sha256_strategy
    bd_run_meta["start_time"] = start_time_str
    bd_run_meta["end_time"] = end_time_str
    bd_run_meta["elapsed_seconds"] = round(elapsed, 2)
    bd_run_meta["final_status"] = "completed"
    bd_run_meta["processed_rows"] = processed_rows
    bd_run_meta["chunk_count"] = chunk_count
    bd_run_meta["chunk_size"] = chunk_size
    bd_run_meta["strategy"] = "chunked_full_scan"
    bd_run_meta["full_scan"] = True
    bd_run_meta["sampling_used"] = False
    # v1.7.1 (UP-011-FIX): generated_file_count equals the number of unique
    # files in generated_files (8 without forecast, 12 with forecast).
    # v1.8.0 (UP-012): 14 with forecast (added rolling backtest + reliability).
    bd_run_meta["generated_file_count"] = len(set(generated_files))
    bd_run_meta["generated_files"] = generated_files
    if forecast_enabled:
        # v1.7.1 (UP-011-FIX): forecast audit fields must match the config status.
        bd_run_meta["forecast_enabled"] = True
        bd_run_meta["forecast_field"] = forecast_field
        bd_run_meta["forecast_status"] = forecast_status
        bd_run_meta["forecast_not_applicable_reason"] = forecast_reason
        # v1.8.0 (UP-012): rolling validation audit fields, consistent with
        # bigdata_forecast_reliability.json.
        bd_run_meta["rolling_validation_status"] = rolling_status
        bd_run_meta["rolling_validation_reason"] = rolling_reason
        bd_run_meta["rolling_window_count"] = rolling_window_count
        # v1.9.0 (UP-013): risk assessment audit fields, consistent with
        # bigdata_forecast_risk_assessment.json.
        if risk_assessment is not None:
            bd_run_meta["risk_assessment_file"] = "bigdata_forecast_risk_assessment.json"
            bd_run_meta["risk_overall_interpretation"] = risk_assessment.get("overall_interpretation", "")
            bd_run_meta["risk_rule_statuses"] = {
                s.get("code", ""): s.get("status", "") for s in risk_assessment.get("signals", [])
            }
    with open(bd_run_meta_path, "w", encoding="utf-8") as f:
        json.dump(bd_run_meta, f, ensure_ascii=False, indent=2)

    # Update summary.json and run_metadata.json with the complete file list.
    # v1.7.1 (UP-011-FIX): All three file lists (summary.json.output_files,
    # run_metadata.json.generated_files, bigdata_run_metadata.json.generated_files)
    # are now written once with the same complete, self-closing list.
    summary["output_files"] = generated_files
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    run_meta["generated_file_count"] = len(set(generated_files))
    run_meta["generated_files"] = generated_files
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(run_meta, f, ensure_ascii=False, indent=2)

    # Print summary
    print("\nBig data analysis complete in {:.2f}s".format(elapsed))
    print("Rows: {}, Chunks: {}, Columns: {}".format(processed_rows, chunk_count, len(first_chunk.columns)))
    print("Numeric fields: {}, Date fields: {}".format(len(numeric_fields), len(date_fields)))
    if output_dir:
        print("Output directory: {}".format(output_dir))
        print("Generated {} files".format(len(generated_files)))

    return "\n".join(report_lines)


def summarize_csv(file_path, output_dir=None, user_intent="", is_business_mode=None,
                  is_modeling_mode=None, target_field=None):
    """Main analysis function. Performs full CSV analysis."""
    start_time = time.time()
    start_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    df = pd.read_csv(file_path, encoding="utf-8", keep_default_na=False, na_values=[])
    # v1.2.6: Save raw DataFrame before any conversion for parse failure checking
    raw_df = df.copy()
    # v1.2.5: Convert truly empty strings to NaN for pandas processing,
    # but preserve text 'None', 'NULL', 'N/A', 'NaN', '-' as-is.
    # We first record raw missing (empty/whitespace-only cells) before conversion.
    raw_missing_before = {}
    for col in df.columns:
        empty_count = 0
        for idx in df.index:
            val = df.loc[idx, col]
            if isinstance(val, str) and val.strip() == "":
                empty_count += 1
            elif val == "" or val is None:
                empty_count += 1
        if empty_count > 0:
            raw_missing_before[col] = empty_count
    # Now convert empty strings to NaN for downstream processing
    df = df.replace(r"^\s*$", np.nan, regex=True)
    df = df.where(df.notna(), other=np.nan)
    # v1.3.0: Identify marketing boolean fields to preserve raw values
    _marketing_bool_semantics = {"add_to_cart", "checkout_started", "payment_success"}
    _marketing_bool_cols = set()
    for col in df.columns:
        col_norm = _normalize_column(col)
        if col_norm in BUSINESS_FIELD_MAP:
            sem = BUSINESS_FIELD_MAP[col_norm]
            if sem in _marketing_bool_semantics:
                _marketing_bool_cols.add(col)
    # Save raw values for marketing boolean fields before numeric conversion
    _marketing_raw = {}
    for col in _marketing_bool_cols:
        _marketing_raw[col] = df[col].copy()

    # Convert numeric-looking columns to proper numeric types
    for col in df.columns:
        if df[col].dtype == object:
            try:
                converted = pd.to_numeric(df[col], errors="coerce")
                if converted.notna().sum() / max(len(df), 1) >= 0.5:
                    df[col] = converted
            except Exception:
                pass

    # Restore raw values for marketing boolean fields
    for col, raw_vals in _marketing_raw.items():
        df[col] = raw_vals
    row_count = len(df)
    date_col = _detect_date_column(df)
    if date_col:
        df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    numeric_fields, categorical_fields, id_like_fields = _classify_columns(df, date_col)
    # v1.4.1: Convert string-numeric columns to actual numeric types
    for col in numeric_fields:
        if not pd.api.types.is_numeric_dtype(df[col]):
            df[col] = pd.to_numeric(df[col], errors="coerce")
    agg_semantics = _detect_aggregation_semantics(df, date_col)
    date_range = {}
    if date_col:
        valid_dates = df[date_col].dropna()
        if len(valid_dates) > 0:
            date_range = {"min": str(valid_dates.min()), "max": str(valid_dates.max())}
    discount_info = _detect_discount_columns(df)
    base_amount_info = _detect_base_amount_columns(df)
    rev_col = _get_mapped_column(df, "revenue")
    business_rule_result = _compute_business_rule(df, discount_info, base_amount_info, rev_col)
    # v1.2.6: raw missing analysis with parse failure tracking
    raw_missing_total, raw_missing_by_column, nonempty_parse_failures, nonempty_parse_failure_examples = \
        _analyze_raw_missing(df, raw_missing_before, numeric_fields, date_col, raw_df)
    anomaly_info = _detect_anomaly_candidates(df, numeric_fields, categorical_fields)
    if is_business_mode is None:
        is_business_mode, detect_reason = _detect_business_mode(df, user_intent)
    else:
        detect_reason = "user_forced"
    # UP-014-FIX only changes the true general-mode output contract. Business
    # and modeling modes retain their prior time-series behavior and schemas.
    is_general_mode = not is_business_mode and not is_modeling_mode
    charts = []
    chart_dir = output_dir if output_dir else None
    # Charts are generated before the report writers below. Create a caller's
    # new output directory here so a valid --output-dir never causes every
    # chart writer to fail merely because the directory did not already exist.
    if chart_dir:
        os.makedirs(chart_dir, exist_ok=True)
    # v1.2.5: detect CJK font for chart labels
    cjk_available, cjk_font = _detect_cjk_font()
    corr_path = None
    if len(numeric_fields) >= 2 and chart_dir:
        try:
            fig, ax = plt.subplots(figsize=(10, 8))
            corr = df[numeric_fields].corr()
            sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", ax=ax)
            ax.set_title("Correlation Heatmap")
            fig.tight_layout()
            corr_path = os.path.join(chart_dir, "correlation_heatmap.png")
            fig.savefig(corr_path, dpi=150, bbox_inches="tight")
            plt.close(fig)
        except Exception:
            corr_path = None
    charts.append(("correlation_heatmap", corr_path))
    # v1.9.3 (UP-014-FIX): complete the time-series chart contract for
    # general mode without altering business or modeling behavior. Revenue
    # keeps its historic daily-sum chart; a true general-mode CSV without a
    # revenue field gets a deterministic first usable numeric field, daily mean.
    ts_path = None
    time_series_info = None
    if is_general_mode:
        time_series_info = {
            "status": "not_applicable_no_date",
            "date_field": date_col,
            "metric_field": None,
            "aggregation": None,
            "chart_file": None,
            "is_revenue": None,
            "reason": "未检测到日期字段",
        }

    if date_col and chart_dir and (rev_col or is_general_mode):
        metric_field = rev_col
        aggregation = "daily_sum" if rev_col else None
        is_revenue = bool(rev_col)
        if metric_field is None:
            for col in numeric_fields:
                if col not in id_like_fields and df[col].notna().sum() > 0:
                    metric_field = col
                    aggregation = "daily_mean"
                    break

        if metric_field is None and is_general_mode:
            time_series_info = {
                "status": "not_applicable_no_numeric_field",
                "date_field": date_col,
                "metric_field": None,
                "aggregation": None,
                "chart_file": None,
                "is_revenue": None,
                "reason": "日期字段有效但没有可用数值字段，无法生成时间序列图",
            }
        elif metric_field is not None:
            valid_points = df.loc[df[date_col].notna() & df[metric_field].notna(), [date_col, metric_field]]
            distinct_dates = valid_points[date_col].dt.date.nunique()
            if is_general_mode and distinct_dates < 2:
                time_series_info = {
                    "status": "not_applicable_insufficient_distinct_dates",
                    "date_field": date_col,
                    "metric_field": metric_field,
                    "aggregation": aggregation,
                    "chart_file": None,
                    "is_revenue": is_revenue,
                    "reason": "具有有效数值的不同日期不足 2 个，无法生成时间序列图",
                }
            else:
                fig = None
                try:
                    fig, ax = plt.subplots(figsize=(12, 5))
                    if is_revenue:
                        ts_data = valid_points.groupby(valid_points[date_col].dt.date)[metric_field].sum()
                    else:
                        ts_data = valid_points.groupby(valid_points[date_col].dt.date)[metric_field].mean()
                    ax.plot(ts_data.index.astype(str), ts_data.values, marker="o", linestyle="-")
                    if cjk_available:
                        ax.set_xlabel("日期")
                        if is_revenue:
                            ax.set_ylabel("收入")
                            ax.set_title("收入时间序列")
                        else:
                            ax.set_ylabel(metric_field + " (按日平均值)")
                            ax.set_title(metric_field + " 时间序列 (按日平均值)")
                    else:
                        ax.set_xlabel("Date")
                        if is_revenue:
                            ax.set_ylabel("Revenue")
                            ax.set_title("Revenue Time Series")
                        else:
                            ax.set_ylabel(metric_field + " (daily mean)")
                            ax.set_title(metric_field + " Time Series (daily mean)")
                    plt.xticks(rotation=45)
                    fig.tight_layout()
                    ts_path = os.path.join(chart_dir, "time_series_analysis.png")
                    fig.savefig(ts_path, dpi=150, bbox_inches="tight")
                    if not os.path.isfile(ts_path) or os.path.getsize(ts_path) <= 0:
                        raise RuntimeError("time_series_analysis.png 未成功写入")
                    if is_general_mode:
                        time_series_info = {
                            "status": "completed",
                            "date_field": date_col,
                            "metric_field": metric_field,
                            "aggregation": aggregation,
                            "chart_file": "time_series_analysis.png",
                            "is_revenue": is_revenue,
                        }
                except Exception as e:
                    ts_path = None
                    if is_general_mode:
                        time_series_info = {
                            "status": "failed",
                            "date_field": date_col,
                            "metric_field": metric_field,
                            "aggregation": aggregation,
                            "chart_file": None,
                            "is_revenue": is_revenue,
                            "reason": "时间序列图生成失败: " + str(e),
                        }
                finally:
                    if fig is not None:
                        plt.close(fig)
    elif is_general_mode and date_col and not chart_dir:
        time_series_info = {
            "status": "not_applicable_no_output_dir",
            "date_field": date_col,
            "metric_field": None,
            "aggregation": None,
            "chart_file": None,
            "is_revenue": None,
            "reason": "未提供输出目录，无法生成时间序列图",
        }
    charts.append(("time_series", ts_path))
    dist_path = None
    if numeric_fields and chart_dir:
        try:
            plot_cols = numeric_fields[:4]
            n_plots = len(plot_cols)
            fig, axes = plt.subplots(1, n_plots, figsize=(5 * n_plots, 4))
            if n_plots == 1:
                axes = [axes]
            for ax, col in zip(axes, plot_cols):
                ax.hist(df[col].dropna(), bins=30, edgecolor="black", alpha=0.7)
                if cjk_available:
                    ax.set_title(col + "\n分布")
                    ax.set_xlabel(col)
                    ax.set_ylabel("频数")
                else:
                    ax.set_title(col + "\nDistribution")
                    ax.set_xlabel(col)
                    ax.set_ylabel("Frequency")
            fig.tight_layout()
            dist_path = os.path.join(chart_dir, "distributions.png")
            fig.savefig(dist_path, dpi=150, bbox_inches="tight")
            plt.close(fig)
        except Exception:
            dist_path = None
    charts.append(("distributions", dist_path))
    cat_dist_path = None
    if categorical_fields and chart_dir:
        try:
            plot_cols = [c for c in categorical_fields if c != date_col][:4]
            if plot_cols:
                n_plots = len(plot_cols)
                fig, axes = plt.subplots(1, n_plots, figsize=(5 * n_plots, 4))
                if n_plots == 1:
                    axes = [axes]
                for ax, col in zip(axes, plot_cols):
                    vc = df[col].value_counts().head(10)
                    ax.bar(range(len(vc)), vc.values)
                    ax.set_xticks(range(len(vc)))
                    ax.set_xticklabels(vc.index, rotation=45, ha="right")
                    if cjk_available:
                        ax.set_title(col + "\nTop 分类")
                        ax.set_ylabel("计数")
                    else:
                        ax.set_title(col + "\nTop Categories")
                        ax.set_ylabel("Count")
                fig.tight_layout()
                cat_dist_path = os.path.join(chart_dir, "categorical_distributions.png")
                fig.savefig(cat_dist_path, dpi=150, bbox_inches="tight")
                plt.close(fig)
        except Exception:
            cat_dist_path = None
    charts.append(("categorical_distributions", cat_dist_path))
    output_files = []
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        p1 = _write_analysis_report(df, date_col, numeric_fields, categorical_fields,
                                     id_like_fields, date_range, agg_semantics,
                                     business_rule_result, charts, output_dir, file_path,
                                     discount_info, base_amount_info,
                                     raw_missing_total, raw_missing_by_column,
                                     nonempty_parse_failures, anomaly_info,
                                     nonempty_parse_failure_examples,
                                     time_series_info if is_general_mode else None)
        if p1:
            output_files.append(p1)
        p2 = _write_data_quality_report(df, date_col, numeric_fields, categorical_fields,
                                         id_like_fields, output_dir,
                                         raw_missing_total, raw_missing_by_column,
                                         nonempty_parse_failures, anomaly_info,
                                         nonempty_parse_failure_examples)
        if p2:
            output_files.append(p2)
        p3 = _write_column_profile(df, output_dir, raw_missing_by_column, nonempty_parse_failures)
        if p3:
            output_files.append(p3)
        for _, path in charts:
            if path:
                output_files.append(path)
    business_output_files = []
    if is_business_mode and output_dir:
        p4 = _write_business_rule_check(df, discount_info, base_amount_info, rev_col, output_dir,
                                          business_rule_result)
        if p4:
            output_files.append(p4)
        field_mapping = _build_field_mapping(df)
        field_map = {}
        for fm in field_mapping:
            if fm["business_semantic"]:
                for sem_key, sem_val in BUSINESS_SEMANTIC_NAMES.items():
                    if sem_val == fm["business_semantic"]:
                        field_map[sem_key] = fm["source_column"]
                        break
        # v1.3.0: Marketing analyst submode detection and output
        is_marketing, marketing_grain, marketing_reason = _detect_marketing_mode(df, field_map, user_intent)
        # v1.3.1: Pass marketing_grain to KPI computation for session-level revenue口径
        kpis = _compute_business_kpis(df, field_map, date_col, marketing_grain=marketing_grain if is_marketing else None)
        monthly_data = _compute_monthly_metrics(df, field_map, date_col, kpis)
        breakdown_data = _compute_dimension_breakdown(df, field_map, kpis)
        contribution_data = _compute_contribution_analysis(df, field_map, date_col, kpis)
        if is_marketing:
            marketing_field_mapping_data = _build_marketing_field_mapping(df, field_map)
            funnel_data = _compute_marketing_funnel(df, field_map, marketing_grain)
            perf_data = _compute_campaign_performance(df, field_map, marketing_grain)
            ab_data = _compute_ab_comparison(df, field_map, marketing_grain)
            p_mkt1 = _write_marketing_field_mapping(marketing_field_mapping_data, output_dir)
            if p_mkt1:
                business_output_files.append(p_mkt1)
            p_mkt2 = _write_marketing_funnel_metrics(funnel_data, output_dir)
            if p_mkt2:
                business_output_files.append(p_mkt2)
            p_mkt3 = _write_marketing_campaign_performance(perf_data, output_dir)
            if p_mkt3:
                business_output_files.append(p_mkt3)
            p_mkt4 = _write_marketing_ab_comparison(ab_data, output_dir)
            if p_mkt4:
                business_output_files.append(p_mkt4)
            p_mkt5 = _write_marketing_analysis_report(df, field_map, marketing_grain, funnel_data,
                                                       perf_data, ab_data, output_dir, file_path,
                                                       True, row_count, marketing_field_mapping_data)
            if p_mkt5:
                business_output_files.append(p_mkt5)
        p = _write_business_field_mapping(field_mapping, output_dir)
        if p:
            business_output_files.append(p)
        p = _write_metric_dictionary(kpis, output_dir)
        if p:
            business_output_files.append(p)
        p = _write_business_kpi_summary(kpis, field_mapping, monthly_data, output_dir, file_path)
        if p:
            business_output_files.append(p)
        p = _write_monthly_business_metrics(monthly_data, output_dir)
        if p:
            business_output_files.append(p)
        p = _write_dimension_breakdown(breakdown_data, output_dir)
        if p:
            business_output_files.append(p)
        p = _write_contribution_analysis(contribution_data, output_dir)
        if p:
            business_output_files.append(p)
        if monthly_data and chart_dir:
            try:
                fig, ax = plt.subplots(figsize=(12, 5))
                periods = [r["period"] for r in monthly_data]
                revenues = [r["revenue"] if r["revenue"] is not None else 0 for r in monthly_data]
                ax.bar(periods, revenues, alpha=0.7)
                if cjk_available:
                    ax.set_xlabel("月份")
                    ax.set_ylabel("净收入 (元)")
                    ax.set_title("月度收入趋势")
                else:
                    ax.set_xlabel("Month")
                    ax.set_ylabel("Revenue")
                    ax.set_title("Monthly Revenue Trend")
                plt.xticks(rotation=45)
                fig.tight_layout()
                rev_chart_path = os.path.join(chart_dir, "monthly_revenue_trend.png")
                fig.savefig(rev_chart_path, dpi=150, bbox_inches="tight")
                plt.close(fig)
                business_output_files.append(rev_chart_path)
            except Exception:
                pass
        if breakdown_data and chart_dir:
            try:
                region_data = [b for b in breakdown_data if b["dimension"] == "地区" and b["revenue"] is not None]
                if region_data:
                    region_data.sort(key=lambda x: x["revenue"], reverse=True)
                    fig, ax = plt.subplots(figsize=(10, 5))
                    labels = [r["dimension_value"] for r in region_data[:10]]
                    values = [r["revenue"] for r in region_data[:10]]
                    ax.bar(labels, values, alpha=0.7)
                    if cjk_available:
                        ax.set_xlabel("地区")
                        ax.set_ylabel("净收入 (元)")
                        ax.set_title("各地区收入对比 (Top 10)")
                    else:
                        ax.set_xlabel("Region")
                        ax.set_ylabel("Revenue")
                        ax.set_title("Revenue by Region (Top 10)")
                    plt.xticks(rotation=45)
                    fig.tight_layout()
                    dim_chart_path = os.path.join(chart_dir, "dimension_revenue_comparison.png")
                    fig.savefig(dim_chart_path, dpi=150, bbox_inches="tight")
                    plt.close(fig)
                    business_output_files.append(dim_chart_path)
            except Exception:
                pass
        # Write business report last so it can list all generated files
        p = _write_business_analysis_report(df, kpis, field_map, date_col, monthly_data,
                                             breakdown_data, contribution_data, output_dir,
                                             file_path, True, row_count, business_rule_result,
                                             actual_files=output_files + business_output_files,
                                             anomaly_info=anomaly_info)
        if p:
            business_output_files.append(p)

    # v1.4.0 - Modeling data mining mode
    modeling_output_files = []
    if is_modeling_mode and target_field:
        print(f"\nModeling mode active. Target field: {target_field}")
        modeling_result = _run_binary_classification(df, target_field, output_dir, file_path, start_time, start_time_str)
        modeling_output_files = modeling_result[0]
        print(f"Modeling files generated: {len(modeling_output_files)}")

    all_output_files = output_files + business_output_files + modeling_output_files
    summary_path = _write_summary_json(df, date_col, numeric_fields, categorical_fields,
                                       id_like_fields, date_range, business_rule_result,
                                       charts, all_output_files, output_dir, file_path,
                                       raw_missing_total, raw_missing_by_column,
                                       nonempty_parse_failures, anomaly_info,
                                       nonempty_parse_failure_examples,
                                       time_series_info if is_general_mode else None)
    if summary_path:
        all_output_files.append(summary_path)
    end_time = time.time()
    elapsed = end_time - start_time
    end_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if output_dir:
        submode_val = "marketing_analyst" if (is_business_mode and is_marketing) else None
        mkt_grain_val = marketing_grain if (is_business_mode and is_marketing) else None
        # v1.4.0: modeling mode takes priority for mode label
        if is_modeling_mode:
            mode_label = "modeling_data_mining"
        else:
            mode_label = "business_analyst" if is_business_mode else "general"
        metadata = _write_run_metadata(file_path, df, start_time_str, end_time_str, elapsed,
                                        all_output_files, True,
                                        mode_label,
                                        submode=submode_val,
                                        marketing_data_grain=mkt_grain_val,
                                        time_series_info=time_series_info if is_general_mode else None)
        meta_path = os.path.join(output_dir, "run_metadata.json")
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
        all_output_files.append(meta_path)
    if output_dir:
        missing = [p for p in all_output_files if p and not os.path.exists(p)]
        if missing:
            print("WARNING: " + str(len(missing)) + " output files not found after write:")
            for m in missing:
                print("  - " + m)
    if output_dir:
        final_files = sorted([
            os.path.join(output_dir, f)
            for f in os.listdir(output_dir)
            if os.path.isfile(os.path.join(output_dir, f))
        ])
        seen = set()
        final_files_dedup = []
        for p in final_files:
            if p not in seen:
                seen.add(p)
                final_files_dedup.append(p)
        final_files = final_files_dedup
        all_exist = all(os.path.exists(p) for p in final_files)
        all_in_dir = all(p.startswith(output_dir) for p in final_files)
        summary = OrderedDict()
        summary["skill_name"] = "csv-data-analyst"
        summary["skill_version"] = SKILL_VERSION
        summary["source_file"] = file_path
        summary["rows"] = len(df)
        summary["columns"] = len(df.columns)
        summary["column_names"] = list(df.columns)
        summary["date_fields"] = [date_col] if date_col else []
        summary["numeric_fields"] = numeric_fields
        summary["categorical_fields"] = categorical_fields
        summary["id_like_fields"] = id_like_fields
        summary["missing_values"] = raw_missing_total if raw_missing_total is not None else int(df.isnull().sum().sum())
        summary["duplicate_rows"] = int(df.duplicated().sum())
        # v1.2.6: data_quality object in final summary rewrite
        dq = OrderedDict()
        dq["raw_missing_total"] = raw_missing_total
        dq["raw_missing_by_column"] = raw_missing_by_column
        dq["nonempty_parse_failures"] = nonempty_parse_failures
        dq["nonempty_parse_failure_examples"] = nonempty_parse_failure_examples if nonempty_parse_failure_examples else []
        dq["duplicate_rows"] = int(df.duplicated().sum())
        if anomaly_info:
            dq["anomaly_candidate_count"] = anomaly_info.get("anomaly_candidate_count", 0)
            dq["anomaly_detection_methods"] = anomaly_info.get("anomaly_detection_methods", [])
            dq["anomaly_candidate_examples"] = anomaly_info.get("anomaly_candidates", [])
        else:
            dq["anomaly_candidate_count"] = 0
            dq["anomaly_detection_methods"] = []
            dq["anomaly_candidate_examples"] = []
        summary["data_quality"] = dq
        if date_col:
            summary["date_range"] = {"min": str(date_range["min"]), "max": str(date_range["max"])}
        if business_rule_result:
            summary["business_rule_status"] = business_rule_result.get("rule_status", "not_applicable")
            summary["business_rule"] = business_rule_result
        else:
            summary["business_rule_status"] = "not_applicable"
        if is_general_mode:
            summary["time_series_info"] = time_series_info
        summary["charts"] = [os.path.basename(c[1]) for c in charts if c[1]]
        summary["output_files"] = final_files
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        metadata = OrderedDict()
        metadata["skill_version"] = SKILL_VERSION
        metadata["upgrade_id"] = UPGRADE_ID
        metadata["mode"] = mode_label
        if is_business_mode and is_marketing:
            metadata["submode"] = "marketing_analyst"
            metadata["marketing_data_grain"] = marketing_grain
        if is_general_mode:
            metadata["time_series_info"] = time_series_info
        metadata["source_file"] = file_path
        metadata["source_file_size_bytes"] = os.path.getsize(file_path) if os.path.exists(file_path) else 0
        # v1.2.5: source file SHA-256
        sha256_hash = ""
        if os.path.exists(file_path):
            try:
                with open(file_path, "rb") as f:
                    sha256_hash = hashlib.sha256(f.read()).hexdigest()
            except Exception:
                sha256_hash = ""
        metadata["source_file_sha256"] = sha256_hash
        metadata["rows"] = len(df)
        metadata["columns"] = len(df.columns)
        metadata["start_time"] = start_time_str
        metadata["end_time"] = end_time_str
        metadata["elapsed_seconds"] = round(elapsed, 2)
        metadata["is_full_scan"] = True
        metadata["output_directory"] = output_dir
        metadata["generated_file_count"] = len(final_files)
        metadata["all_output_files_exist"] = all_exist
        metadata["generated_files"] = final_files
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
        all_output_files = final_files
    report = _write_analysis_report(df, date_col, numeric_fields, categorical_fields,
                                     id_like_fields, date_range, agg_semantics,
                                     business_rule_result, charts, None, file_path,
                                     discount_info, base_amount_info,
                                     raw_missing_total, raw_missing_by_column,
                                     nonempty_parse_failures, anomaly_info,
                                     nonempty_parse_failure_examples,
                                     time_series_info if is_general_mode else None)
    elapsed = time.time() - start_time
    print("\nAnalysis complete in " + format(elapsed, '.2f') + "s")
    print("Rows: " + format(row_count, ',') + ", Columns: " + str(len(df.columns)))
    print("Date field: " + str(date_col))
    print("Numeric fields: " + str(len(numeric_fields)))
    print("Categorical fields: " + str(len(categorical_fields)))
    if is_modeling_mode:
        print("Modeling mode: True (target: " + str(target_field) + ")")
    else:
        print("Business mode: " + str(is_business_mode) + " (" + str(detect_reason if not is_business_mode is None else '') + ")")
    if output_dir:
        print("Output directory: " + output_dir)
        print("Generated " + str(len(all_output_files)) + " files")
    return report


def main():
    """CLI entry point."""
    import argparse
    parser = argparse.ArgumentParser(description="CSV Data Analyst v" + SKILL_VERSION)
    parser.add_argument("file_path", nargs="?", default=None, help="Path to CSV file")
    parser.add_argument("--output-dir", default=None, help="Output directory for generated files")
    parser.add_argument("--business", action="store_true", help="Force business analyst mode")
    parser.add_argument("--intent", default="", help="User intent text for mode detection")
    # v1.4.0 - Modeling mode
    parser.add_argument("--modeling", action="store_true", help="Force modeling data mining mode")
    parser.add_argument("--target-field", default=None, help="Target field for binary classification")
    # v1.6.0 - Big data analyst mode
    parser.add_argument("--bigdata", action="store_true", help="Force big data analyst mode")
    parser.add_argument("--chunk-size", type=int, default=BIGDATA_DEFAULT_CHUNK_SIZE,
                        help="Chunk size for big data mode (default: {})".format(BIGDATA_DEFAULT_CHUNK_SIZE))
    # v1.7.0 - Forecast mode
    parser.add_argument("--forecast", action="store_true", help="Enable monthly trend forecasting (requires --bigdata and --forecast-field)")
    parser.add_argument("--forecast-field", default=None, help="Numeric field to forecast")
    parser.add_argument("--date-field", default=None, help="Date field for monthly aggregation (auto-detected if exactly one date field)")
    parser.add_argument("--forecast-horizon", type=int, default=3,
                        help="Number of future months to forecast (default: 3, range: 1-12)")
    parser.add_argument("--forecast-holdout-periods", type=int, default=6,
                        help="Number of holdout months for backtest (default: 6, range: 3-12)")
    args = parser.parse_args()
    file_path = args.file_path
    if not file_path:
        skill_dir = Path(__file__).resolve().parent.parent
        file_path = str(skill_dir / "resources" / "sample.csv")
        print("No file specified, using sample: " + file_path)

    # v1.7.0: Forecast validation
    if args.forecast:
        if not args.bigdata:
            print("错误: --forecast 必须与 --bigdata 同时使用。单独使用 --forecast 不被允许。")
            return ""
        if not args.forecast_field:
            print("错误: --forecast 需要 --forecast-field <字段> 指定预测数值字段。")
            return ""
        if args.business:
            print("错误: --forecast 与 --business 互斥，不能同时使用。")
            return ""
        if args.modeling:
            print("错误: --forecast 与 --modeling 互斥，不能同时使用。")
            return ""
        if args.forecast_horizon < 1 or args.forecast_horizon > 12:
            print("错误: --forecast-horizon 必须在 1 至 12 之间，收到: {}".format(args.forecast_horizon))
            return ""
        if args.forecast_holdout_periods < 3 or args.forecast_holdout_periods > 12:
            print("错误: --forecast-holdout-periods 必须在 3 至 12 之间，收到: {}".format(args.forecast_holdout_periods))
            return ""

    # v1.6.0: Mutual exclusion check — bigdata vs business vs modeling
    if args.bigdata:
        if args.business:
            print("错误: --bigdata 与 --business 互斥，不能同时使用。请选择一种模式。")
            return ""
        if args.modeling:
            print("错误: --bigdata 与 --modeling 互斥，不能同时使用。请选择一种模式。")
            return ""
        # Validate chunk size
        if args.chunk_size <= 0:
            print("错误: --chunk-size 必须为正整数，收到: {}".format(args.chunk_size))
            return ""
        # Route to bigdata mode BEFORE any full-table read
        result = _run_bigdata_analyst(
            file_path,
            output_dir=args.output_dir,
            chunk_size=args.chunk_size,
            forecast_enabled=args.forecast,
            forecast_field=args.forecast_field,
            date_field=args.date_field,
            forecast_horizon=args.forecast_horizon,
            forecast_holdout_periods=args.forecast_holdout_periods,
        )
        print(result)
        return 0

    result = summarize_csv(
        file_path,
        output_dir=args.output_dir,
        user_intent=args.intent,
        is_business_mode=True if args.business else None,
        is_modeling_mode=True if args.modeling else None,
        target_field=args.target_field,
    )
    print(result)


if __name__ == "__main__":
    raise SystemExit(main())
