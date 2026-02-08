from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

ALLOWED_SPLITS = {"train", "val", "test", "validation"}


def _die(msg: str) -> None:
    print(f"❌ {msg}")
    raise SystemExit(1)


def _warn(msg: str, strict: bool) -> None:
    if strict:
        _die(msg)
    print(f"⚠️  {msg}")


def _read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path)


def _assert_cols(df: pd.DataFrame, expected: list[str], name: str, strict: bool) -> None:
    """Validate columns against the data dictionary.

    - If columns are missing/extra -> error (always).
    - If only the *order* differs -> warning (never fatal), because CSV column order
      is not semantically meaningful.
    """
    got = list(df.columns)

    if got == expected:
        return

    missing = [c for c in expected if c not in got]
    extra = [c for c in got if c not in expected]

    # Real mismatch: missing/extra columns
    if missing or extra:
        _die(
            f"{name}: columns mismatch.\n"
            f"- missing: {missing[:15]}{'...' if len(missing) > 15 else ''}\n"
            f"- extra:   {extra[:15]}{'...' if len(extra) > 15 else ''}"
        )

    # Same set of columns, different order -> warn only
    _warn(
        f"{name}: columns have the same set as the dictionary, but the order differs. "
        f"(This is OK.)",
        strict=False,
    )


def _assert_unique(series: pd.Series, name: str, strict: bool) -> None:
    s = series.dropna()
    dups = s[s.duplicated()]
    if len(dups) > 0:
        _warn(f"{name}: {len(dups)} duplicate IDs. Sample: {dups.head(5).tolist()}", strict)


def _assert_fk(
    child: pd.DataFrame,
    child_col: str,
    parent: pd.DataFrame,
    parent_col: str,
    child_name: str,
    parent_name: str,
    strict: bool,
) -> None:
    c = child[child_col].dropna()
    p = set(parent[parent_col].dropna().unique())
    missing = sorted(set(c.unique()) - p)
    if missing:
        _warn(
            f"{child_name}.{child_col}: {len(missing)} values not present in "
            f"{parent_name}.{parent_col}. Sample: {missing[:5]}",
            strict,
        )


def _assert_in_set(series: pd.Series, allowed: set[str], name: str, strict: bool) -> None:
    s = series.dropna().astype(str)
    bad = s[~s.isin(allowed)]
    if len(bad) > 0:
        _warn(
            f"{name}: {len(bad)} values not in {sorted(allowed)}. Sample: {bad.head(5).tolist()}",
            strict,
        )


def _assert_nonneg(series: pd.Series, name: str, strict: bool) -> None:
    s = pd.to_numeric(series, errors="coerce")
    bad = s[s < 0]
    if len(bad) > 0:
        _warn(f"{name}: {len(bad)} negative values. Sample: {bad.head(5).tolist()}", strict)


def _assert_range(series: pd.Series, lo: float, hi: float, name: str, strict: bool) -> None:
    s = pd.to_numeric(series, errors="coerce")
    bad = s[(s < lo) | (s > hi)]
    if len(bad) > 0:
        _warn(
            f"{name}: {len(bad)} values outside [{lo}, {hi}]. Sample: {bad.head(5).tolist()}",
            strict,
        )


def _assert_bool(series: pd.Series, name: str, strict: bool) -> None:
    # Accept bool dtype or 0/1
    if pd.api.types.is_bool_dtype(series):
        return
    s = series.dropna().astype(str)
    allowed = {"0", "1", "True", "False", "true", "false"}
    bad = s[~s.isin(allowed)]
    if len(bad) > 0:
        _warn(f"{name}: {len(bad)} values not boolean-like. Sample: {bad.head(5).tolist()}", strict)


def _assert_timestamp(series: pd.Series, name: str, strict: bool) -> None:
    s = series.dropna().astype(str)
    parsed = pd.to_datetime(s, errors="coerce", utc=True)
    bad = s[parsed.isna()]
    if len(bad) > 0:
        _warn(
            f"{name}: {len(bad)} timestamps not parseable. Sample: {bad.head(5).tolist()}",
            strict,
        )


def _assert_group_safe_split(
    df: pd.DataFrame,
    group_col: str,
    split_col: str,
    name: str,
    strict: bool,
) -> None:
    if group_col not in df.columns or split_col not in df.columns:
        return
    nunique = df.groupby(group_col)[split_col].nunique(dropna=True)
    bad_groups = nunique[nunique > 1]
    if len(bad_groups) > 0:
        sample = bad_groups.head(5).to_dict()
        _warn(f"{name}: split not group-safe by {group_col}. Sample: {sample}", strict)


def _load_expected_columns_from_dictionary(dict_path: Path) -> dict[str, list[str]]:
    dd = pd.read_csv(dict_path)
    expected: dict[str, list[str]] = {}
    for table_file, g in dd.groupby("table_file"):
        expected[table_file] = list(g["column"].astype(str))
    return expected


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Validate LLM System Ops Telemetry (Synthetic) dataset files."
    )
    p.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Directory containing CSV files.",
    )
    p.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as errors (non-zero exit).",
    )
    return p.parse_args()


def main() -> None:
    args = parse_args()
    data_dir: Path = args.data_dir
    strict: bool = args.strict

    if not data_dir.exists():
        _die(f"--data-dir does not exist: {data_dir.resolve()}")

    required = [
        "llm_system_interactions.csv",
        "llm_system_sessions_summary.csv",
        "llm_system_users_summary.csv",
        "llm_system_prompts_lookup.csv",
        "llm_system_instruction_tuning_samples.csv",
    ]
    for f in required:
        if not (data_dir / f).exists():
            _die(f"Missing required file: {data_dir / f}")

    # Load dictionary if available (best-effort schema check)
    dict_path = Path("data_dictionary.csv")
    expected_cols = _load_expected_columns_from_dictionary(dict_path) if dict_path.exists() else {}

    inter = _read_csv(data_dir / "llm_system_interactions.csv")
    sess = _read_csv(data_dir / "llm_system_sessions_summary.csv")
    users = _read_csv(data_dir / "llm_system_users_summary.csv")
    prompts = _read_csv(data_dir / "llm_system_prompts_lookup.csv")
    sft = _read_csv(data_dir / "llm_system_instruction_tuning_samples.csv")

    if expected_cols:
        k = "llm_system_interactions.csv"
        _assert_cols(inter, expected_cols[k], k, strict)
        k = "llm_system_sessions_summary.csv"
        _assert_cols(sess, expected_cols[k], k, strict)
        k = "llm_system_users_summary.csv"
        _assert_cols(users, expected_cols[k], k, strict)
        k = "llm_system_prompts_lookup.csv"
        _assert_cols(prompts, expected_cols[k], k, strict)
        k = "llm_system_instruction_tuning_samples.csv"
        _assert_cols(sft, expected_cols[k], k, strict)

    # PK uniqueness
    _assert_unique(inter["interaction_id"], "interactions.interaction_id", strict)
    _assert_unique(sess["session_id"], "sessions_summary.session_id", strict)
    _assert_unique(users["user_id"], "users_summary.user_id", strict)
    _assert_unique(prompts["prompt_id"], "prompts_lookup.prompt_id", strict)
    _assert_unique(sft["sample_id"], "sft_samples.sample_id", strict)

    # Foreign keys
    _assert_fk(inter, "session_id", sess, "session_id", "interactions", "sessions_summary", strict)
    _assert_fk(inter, "user_id", users, "user_id", "interactions", "users_summary", strict)
    _assert_fk(inter, "prompt_id", prompts, "prompt_id", "interactions", "prompts_lookup", strict)

    _assert_fk(sess, "user_id", users, "user_id", "sessions_summary", "users_summary", strict)

    _assert_fk(
        sft,
        "interaction_id",
        inter,
        "interaction_id",
        "sft_samples",
        "interactions",
        strict,
    )
    _assert_fk(sft, "session_id", sess, "session_id", "sft_samples", "sessions_summary", strict)
    _assert_fk(sft, "user_id", users, "user_id", "sft_samples", "users_summary", strict)
    _assert_fk(sft, "prompt_id", prompts, "prompt_id", "sft_samples", "prompts_lookup", strict)

    # Splits
    for name, df in [
        ("interactions", inter),
        ("sessions_summary", sess),
        ("sft_samples", sft),
    ]:
        if "split" in df.columns:
            _assert_in_set(df["split"], ALLOWED_SPLITS, f"{name}.split", strict)

    # Group-safe split (session leakage guard)
    _assert_group_safe_split(inter, "session_id", "split", "interactions", strict)
    _assert_group_safe_split(sft, "session_id", "split", "sft_samples", strict)

    # Timestamps
    if "timestamp_utc" in inter.columns:
        _assert_timestamp(inter["timestamp_utc"], "interactions.timestamp_utc", strict)
    if "start_timestamp_utc" in sess.columns:
        _assert_timestamp(
            sess["start_timestamp_utc"],
            "sessions_summary.start_timestamp_utc",
            strict,
        )
    if "end_timestamp_utc" in sess.columns:
        _assert_timestamp(sess["end_timestamp_utc"], "sessions_summary.end_timestamp_utc", strict)

    # Ranges / sanity (synthetic but should look sane)
    for col in ["temperature", "top_p"]:
        if col in inter.columns:
            _assert_range(inter[col], 0.0, 2.0, f"interactions.{col}", strict)

    for col in ["prompt_tokens", "completion_tokens", "total_tokens", "max_tokens"]:
        if col in inter.columns:
            _assert_nonneg(inter[col], f"interactions.{col}", strict)

    for col in ["latency_ms", "server_latency_ms"]:
        if col in inter.columns:
            _assert_nonneg(inter[col], f"interactions.{col}", strict)

    for col in ["cost_usd", "cost_estimate_usd"]:
        if col in inter.columns:
            _assert_nonneg(inter[col], f"interactions.{col}", strict)

    for col in ["failure_rate", "avg_response_quality_score"]:
        if col in sess.columns:
            if col == "failure_rate":
                _assert_range(sess[col], 0.0, 1.0, f"sessions_summary.{col}", strict)
            else:
                _assert_range(sess[col], 0.0, 1.0, f"sessions_summary.{col}", strict)

    for col in ["overall_failure_rate", "risk_sessions_share"]:
        if col in users.columns:
            _assert_range(users[col], 0.0, 1.0, f"users_summary.{col}", strict)

    for col in ["share_within_template"]:
        if col in prompts.columns:
            _assert_range(prompts[col], 0.0, 1.0, f"prompts_lookup.{col}", strict)

    # Boolean-ish
    for col in [
        "is_weekend",
        "is_peak_hour",
        "user_feedback_observed",
        "response_text_snippet_is_truncated",
    ]:
        if col in inter.columns:
            _assert_bool(inter[col], f"interactions.{col}", strict)

    for col in ["risk_session_flag", "zero_duration_session_flag"]:
        if col in sess.columns:
            _assert_bool(sess[col], f"sessions_summary.{col}", strict)

    for col in ["high_risk_user_flag"]:
        if col in users.columns:
            _assert_bool(users[col], f"users_summary.{col}", strict)

    print("✅ Dataset validation passed.")


if __name__ == "__main__":
    main()
