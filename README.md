# 🤖📈 LLM System Ops Telemetry (Synthetic)

A **synthetic, multi-table dataset** that mimics how real teams log and operate **LLM systems in production**:
requests, latency/cost, failure modes, safety/PII risk, user feedback, and an aligned **SFT (instruction tuning) samples** table.

This repo is designed for **decision-grade ops notebooks** (release gating, risk slices, cost/latency trade-offs) and for
building small **supervised models** from telemetry.

---

## What’s inside

**Data (`data/`)**
- `llm_system_interactions.csv` — one row per interaction (request/response + telemetry)
- `llm_system_sessions_summary.csv` — per-session aggregates + risk flags
- `llm_system_users_summary.csv` — per-user aggregates + risk flags
- `llm_system_prompts_lookup.csv` — prompt templates + metadata (use-case, SHA, distribution)
- `llm_system_instruction_tuning_samples.csv` — SFT-ready prompt/response pairs + metadata

**Dictionary**
- `docs/data_dictionary.md` — human-readable dictionary
- `data_dictionary.csv` — machine-readable dictionary (table/column/type/description)

---

## Schema (how to join)

### Keys
- `interactions.session_id` → `sessions_summary.session_id`
- `interactions.user_id` → `users_summary.user_id`
- `interactions.prompt_id` → `prompts_lookup.prompt_id`
- `sft_samples.interaction_id` → `interactions.interaction_id` (aligned sample)
- `sessions_summary.user_id` → `users_summary.user_id`

---

## Important semantics (read before modeling)

- **Synthetic ≠ trivial**: values are generated to resemble real telemetry distributions, but this is not real user data.
- **Split leakage guard**: splits are intended to be **session-safe** (a session should not appear in multiple splits).
- **Risk flags**: “risk” can mean policy violations, PII exposure, jailbreak attempts, or high-severity failures
  (see dictionary notes for each table).

---

## Quickstart (Python)

```bash
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
```

### Validate the dataset

```bash
python scripts/validate_dataset.py --data-dir data
python scripts/validate_dataset.py --data-dir data --strict
```

### Build derived views

```bash
python scripts/build_views.py --data-dir data --out-dir generated
```

Outputs:
- `generated/llm_system_interactions_enriched.csv`
- `generated/llm_system_sft_training_pairs.csv`

### Lint (scripts only)

```bash
python -m ruff check scripts --fix
python -m ruff format scripts
python -m ruff check scripts
```

### Checksums

```bash
python scripts/make_checksums.py
python scripts/make_checksums.py --check
```

Note: checksums are generated with LF line endings; on Windows, set `git config core.autocrlf false`.

## Example query (DuckDB SQL)

```sql
-- Top 10 prompt templates by failure rate (min 500 interactions)
SELECT
  p.instruction_template,
  COUNT(*) AS n,
  AVG(i.is_failure::INT) AS failure_rate,
  AVG(i.latency_ms) AS avg_latency_ms,
  AVG(i.cost_usd) AS avg_cost_usd
FROM read_csv_auto('data/llm_system_interactions.csv') i
JOIN read_csv_auto('data/llm_system_prompts_lookup.csv') p
  ON i.prompt_id = p.prompt_id
GROUP BY 1
HAVING n >= 500
ORDER BY failure_rate DESC
LIMIT 10;
```

---

## Good for (decision-grade notebooks)

- **Release gating:** quality × cost × latency (before/after a model/prompt change)
- **Failure taxonomy:** where errors happen (use-case × risk level × segment)
- **Risk slices:** PII / policy / jailbreak patterns
- **SFT prep:** filter and export aligned prompt/response pairs by use-case or risk

---

## License

See `LICENSE`.
