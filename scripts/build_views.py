from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def _read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path)


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def build_views(data_dir: Path, out_dir: Path) -> None:
    _ensure_dir(out_dir)

    inter = _read_csv(data_dir / "llm_system_interactions.csv")
    sess = _read_csv(data_dir / "llm_system_sessions_summary.csv")
    users = _read_csv(data_dir / "llm_system_users_summary.csv")
    prompts = _read_csv(data_dir / "llm_system_prompts_lookup.csv")
    sft = _read_csv(data_dir / "llm_system_instruction_tuning_samples.csv")

    # Interactions enriched: attach session/user/prompt attributes
    # Keep it reasonably wide, but still useful.
    sess_keep = [
        "session_id",
        "risk_session_flag",
        "failure_rate",
        "total_requests",
        "avg_latency_ms",
        "total_cost_usd",
        "total_tokens",
    ]
    users_keep = [
        "user_id",
        "high_risk_user_flag",
        "overall_failure_rate",
        "avg_csat",
        "total_sessions",
        "total_requests",
    ]
    prompts_keep = [
        "prompt_id",
        "instruction_template",
        "use_case",
        "instruction_text",
        "prompt_sha1",
    ]

    for col in sess_keep:
        if col not in sess.columns:
            sess_keep.remove(col)
    for col in users_keep:
        if col not in users.columns:
            users_keep.remove(col)
    for col in prompts_keep:
        if col not in prompts.columns:
            prompts_keep.remove(col)

    enriched = (
        inter.merge(sess[sess_keep], on="session_id", how="left")
        .merge(users[users_keep], on="user_id", how="left")
        .merge(prompts[prompts_keep], on="prompt_id", how="left")
    )
    enriched_path = out_dir / "llm_system_interactions_enriched.csv"
    enriched.to_csv(enriched_path, index=False)

    # SFT training pairs view: keep the aligned prompt/response plus metadata
    sft_keep = [
        "sample_id",
        "split",
        "use_case",
        "account_tier",
        "country_code",
        "segment",
        "business_impact_tag",
        "prompt_id",
        "instruction_text",
        "sft_user_prompt",
        "sft_assistant_response",
    ]
    # Some columns may be missing in future revisions; keep only those present
    sft_keep = [c for c in sft_keep if c in sft.columns]
    sft_view = sft[sft_keep].copy()
    # Attach prompt template (nice for analysis / filtering)
    if "prompt_id" in sft_view.columns and "instruction_template" in prompts.columns:
        sft_view = sft_view.merge(
            prompts[["prompt_id", "instruction_template"]].drop_duplicates(),
            on="prompt_id",
            how="left",
        )
    sft_path = out_dir / "llm_system_sft_training_pairs.csv"
    sft_view.to_csv(sft_path, index=False)

    print("✅ Wrote:")
    print(f"  - {enriched_path}")
    print(f"  - {sft_path}")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Build derived views from LLM System Ops Telemetry dataset."
    )
    p.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Directory containing raw CSV files.",
    )
    p.add_argument(
        "--out-dir",
        type=Path,
        default=Path("generated"),
        help="Output directory for generated CSV files.",
    )
    return p.parse_args()


def main() -> None:
    args = parse_args()
    build_views(args.data_dir, args.out_dir)


if __name__ == "__main__":
    main()
