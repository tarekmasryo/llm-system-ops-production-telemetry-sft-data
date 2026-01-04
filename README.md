# 🤖📈 LLM System Ops Telemetry (Synthetic)

A **synthetic, production-style, multi-table LLM telemetry dataset** for **LLMOps analytics** and **decision-grade experiments**: monitor **cost**, **latency**, **tokens**, **failures**, **safety flags**, **tool usage**, and **user feedback** at the **interaction** level, aggregated into **sessions** and **users** — plus a **1:1 aligned SFT table** and a **prompt config dimension**.

- **Time (UTC):** 2025-02-01 → 2025-04-30  
- **Core grain:** 1 row = 1 **interaction** (request → response)  
- **Canonical join:** `llm_system_interactions.prompt_id → llm_system_prompts_lookup.prompt_id`  
- **Split:** `split` is deterministic and **group-safe** (derived from `session_id` hashing; prevents session leakage)

> ✅ Synthetic data (safe for teaching / prototyping / portfolio notebooks).  
> ⚠️ Not real user data.  
> ⚠️ `cost_usd` and token fields are **synthetic estimates** (not billing truth).

---

## What’s inside (5 CSVs + dictionary)

- `llm_system_interactions.csv` — **core fact table** (interaction-level telemetry)  
- `llm_system_sessions_summary.csv` — **session aggregates**  
- `llm_system_users_summary.csv` — **user aggregates**  
- `llm_system_prompts_lookup.csv` — **prompt config dimension** keyed by `prompt_id`  
- `llm_system_instruction_tuning_samples.csv` — **SFT samples (1:1)** aligned to interactions  
- `data_dictionary.md` — full schema, types, formulas, and leakage notes  

**Row counts**
- `llm_system_interactions.csv`: 9,000  
- `llm_system_sessions_summary.csv`: 1,595  
- `llm_system_users_summary.csv`: 438  
- `llm_system_prompts_lookup.csv`: 36  
- `llm_system_instruction_tuning_samples.csv`: 9,000  

---

## Schema (how to join)

```text
llm_system_users_summary (user_id)
  └─ llm_system_sessions_summary (session_id, user_id)
      └─ llm_system_interactions (interaction_id, session_id, user_id, prompt_id)
          └─ llm_system_instruction_tuning_samples (sample_id, interaction_id, prompt_id)

llm_system_prompts_lookup (prompt_id)  ──<  llm_system_interactions.prompt_id
```

### Keys

- `llm_system_interactions.csv`
  - PK: `interaction_id`
  - FKs: `session_id`, `user_id`, `prompt_id`
- `llm_system_sessions_summary.csv`
  - PK: `session_id`
  - FK: `user_id`
- `llm_system_users_summary.csv`
  - PK: `user_id`
- `llm_system_prompts_lookup.csv`
  - PK: `prompt_id`
- `llm_system_instruction_tuning_samples.csv`
  - PK: `sample_id`
  - FKs: `interaction_id` (**1:1** with interactions), `prompt_id` (many-to-one to prompts lookup)

---

## Important semantics (read before modeling)

- **Text fields**
  - `llm_system_interactions.csv` includes **`response_text_snippet`** (a truncated preview) with:
    - `response_text_snippet_len_chars`, `response_text_snippet_is_truncated`
  - Full text lives in `llm_system_instruction_tuning_samples.csv`:
    - `raw_request_text`, `raw_response_text`
    - `sft_user_prompt`, `sft_assistant_response`

- **Group-safe split**
  - Use `split` for train/val/test. Avoid random row-level splits, or you may leak session patterns.

- **Leakage note**
  - Some observability fields are redundant by design.  
    Example: when predicting `is_failure`, **drop** `failure_type` and failure-related flags.

---

## Quickstart (Python)

```bash
pip install pandas duckdb pyarrow
```

```python
import pandas as pd

inter   = pd.read_csv("llm_system_interactions.csv")
sess    = pd.read_csv("llm_system_sessions_summary.csv")
users   = pd.read_csv("llm_system_users_summary.csv")
prompts = pd.read_csv("llm_system_prompts_lookup.csv")
sft     = pd.read_csv("llm_system_instruction_tuning_samples.csv")

# Join session aggregates + prompt config onto interactions
df = (inter
      .merge(sess[["session_id", "risk_session_flag", "failure_rate", "total_requests"]],
             on="session_id", how="left")
      .merge(prompts[["prompt_id", "instruction_template", "use_case"]],
             on="prompt_id", how="left"))

print(df.shape)
print(df["split"].value_counts(dropna=False))
```

---

## Example query (DuckDB SQL)

```sql
SELECT
  model_name,
  COUNT(*) AS n,
  AVG(cost_usd) AS avg_cost_usd,
  AVG(latency_ms) AS avg_latency_ms,
  AVG(response_quality_score) AS avg_quality,
  AVG(CASE WHEN is_failure THEN 1 ELSE 0 END) AS failure_rate
FROM read_csv_auto('llm_system_interactions.csv')
GROUP BY 1
ORDER BY avg_quality DESC, avg_cost_usd ASC
LIMIT 10;
```

---

## Good for (decision-grade notebooks)

- Monitoring: trends of cost/tokens/latency/failure, peak-hour slices  
- Failure RCA: tool_error vs hallucination vs safety_block… + retry effectiveness  
- Cost–quality trade-offs: Pareto frontiers, routing suggestions, rollout gating  
- Tool impact: how `tools_used` changes quality/failure/latency  
- CSAT slices: feedback response rate, negative feedback investigation  

---

## License

**CC BY 4.0** — share/adapt with attribution.
