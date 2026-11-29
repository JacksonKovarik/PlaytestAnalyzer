# Evaluation results — fake (fake-deterministic-v1)

Generated 20261129-180112 from commit `1aeaf89` by `python -m eval.run_eval --out eval/results/final`. 54 runs, 0 failed. Token counts are estimated (chars/4).

> **Fake provider:** input-token numbers are chars/4 estimates of the real prompt and are valid for comparing strategies. LLM latency, output tokens and recall are not meaningful for fake runs and are not reported as findings.

## Q1/Q2 — cost, latency and accuracy by strategy (base fixtures)

| dataset | mode | strategy | n | context_chars | input_tokens_median | input_tokens_p95 | tokens_vs_full | evidence_coverage | llm_latency_median | llm_latency_p95 | pipeline_latency_median | est_cost_median | recall_mean | truncated_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| minecraft | controlled | full | 3 | 113,244 | 28,889 | 28,889 | 100% | 1.000 | 0.001 | 0.001 | 0.006 | n/a | n/a | 0.000 |
| minecraft | controlled | sql | 3 | 9,012 | 2,831 | 2,831 | 10% | 0.000 | 0.000 | 0.000 | 0.012 | n/a | n/a | 0.000 |
| minecraft | controlled | hybrid | 3 | 17,483 | 4,948 | 4,948 | 17% | 0.750 | 0.000 | 0.000 | 0.018 | n/a | n/a | 0.000 |
| minecraft | freerange | full | 3 | 113,244 | 28,938 | 28,938 | 100% | 1.000 | 0.001 | 0.001 | 0.006 | n/a | n/a | 0.000 |
| minecraft | freerange | sql | 3 | 9,012 | 2,880 | 2,880 | 10% | 0.000 | 0.000 | 0.000 | 0.012 | n/a | n/a | 0.000 |
| minecraft | freerange | hybrid | 3 | 17,508 | 5,004 | 5,004 | 17% | 0.500 | 0.000 | 0.000 | 0.019 | n/a | n/a | 0.000 |
| strategy | controlled | full | 3 | 6,940 | 2,307 | 2,307 | 100% | 1.000 | 0.000 | 0.000 | 0.002 | n/a | n/a | 0.000 |
| strategy | controlled | sql | 3 | 11,143 | 3,358 | 3,358 | 146% | 0.000 | 0.000 | 0.000 | 0.007 | n/a | n/a | 0.000 |
| strategy | controlled | hybrid | 3 | 15,224 | 4,378 | 4,378 | 190% | 0.500 | 0.000 | 0.000 | 0.009 | n/a | n/a | 0.000 |
| strategy | freerange | full | 3 | 6,940 | 2,336 | 2,336 | 100% | 1.000 | 0.000 | 0.000 | 0.003 | n/a | n/a | 0.000 |
| strategy | freerange | sql | 3 | 11,143 | 3,386 | 3,386 | 145% | 0.000 | 0.000 | 0.000 | 0.007 | n/a | n/a | 0.000 |
| strategy | freerange | hybrid | 3 | 15,423 | 4,456 | 4,456 | 191% | 0.750 | 0.000 | 0.000 | 0.009 | n/a | n/a | 0.000 |

`evidence_coverage`: share of ground-truth defects (with demonstrating raw rows) for which the context still contains at least one such row. `est_cost_median` uses the provider's real usage and eval/prices.yaml; it is n/a for fake runs.

### Estimated input cost per query at list prices (eval/prices.yaml)

| dataset | strategy | input_tokens_median | input_cost_claude-opus-5-5 | input_cost_gpt-5-codex |
|---|---|---|---|---|
| minecraft | full | 28,938 | 0.11575 | 0.03617 |
| minecraft | sql | 2,880 | 0.01152 | 0.00360 |
| minecraft | hybrid | 5,004 | 0.02002 | 0.00626 |
| strategy | full | 2,336 | 0.00934 | 0.00292 |
| strategy | sql | 3,386 | 0.01354 | 0.00423 |
| strategy | hybrid | 4,456 | 0.01782 | 0.00557 |

## Q5 — scaling (turn-based CSV, free-range)

| scale | strategy | n | context_chars | input_tokens_median | evidence_coverage | llm_latency_median | pipeline_latency_median | input_cost_claude-opus-5-5 | input_cost_gpt-5-codex |
|---|---|---|---|---|---|---|---|---|---|
| 1 | full | 3 | 6,940 | 2,336 | 1.000 | 0.000 | 0.003 | 0.009 | 0.003 |
| 1 | sql | 3 | 11,143 | 3,386 | 0.000 | 0.000 | 0.007 | 0.014 | 0.004 |
| 1 | hybrid | 3 | 15,423 | 4,456 | 0.750 | 0.000 | 0.009 | 0.018 | 0.006 |
| 5 | full | 3 | 35,592 | 9,499 | 1.000 | 0.000 | 0.011 | 0.038 | 0.012 |
| 5 | sql | 3 | 11,276 | 3,420 | 0.000 | 0.000 | 0.026 | 0.014 | 0.004 |
| 5 | hybrid | 3 | 15,672 | 4,519 | 0.750 | 0.000 | 0.038 | 0.018 | 0.006 |
| 20 | full | 3 | 144,844 | 36,812 | 1.000 | 0.002 | 0.043 | 0.147 | 0.046 |
| 20 | sql | 3 | 11,441 | 3,461 | 0.000 | 0.000 | 0.103 | 0.014 | 0.004 |
| 20 | hybrid | 3 | 15,849 | 4,563 | 0.750 | 0.000 | 0.160 | 0.018 | 0.006 |

## Q2 — recall of real LLM reports already on file (Phase 2, full-context baseline)

| report | dataset | found | of | recall | chars | defects_found |
|---|---|---|---|---|---|---|
| phase2_gemini_minecraft_freerange_medium.md | minecraft | 6 | 6 | 1.0 | 7641 | mc_harvest_tier, mc_inconsistent_shovel, mc_eat_full_hunger, mc_speed_violation, mc_snapped_camera, mc_action_pacing |
| phase2_openai_strategy_freerange_medium.md | strategy | 3 | 5 | 0.6 | 608 | zero_wood_construction, flat_fee_wood_sale, single_wave_rush |

## Q3 — extensibility (from git)

| change | commit | files_added | files_modified | lines_added | existing_classes_modified |
|---|---|---|---|---|---|
| json-adapter | 8dfafbd | 2 | 0 | 100 | 0 |
| anthropic-provider | 2b027d3 | 2 | 0 | 75 | 0 |
| phase2 provider switch (Gemini -> OpenAI, no port) | 8f3ca4c | 0 | 6 | 36 | 1 |

## Q4 — testability

- pytest: **43 passed, 0 failed, 0 skipped** (`43 passed in 1.01s`), wall time 1.39 s, no network or API key
- layer-dependency violations found by the import check: **0**

## Charts

![tokens_by_strategy.png](charts/tokens_by_strategy.png)
![pipeline_latency_by_strategy.png](charts/pipeline_latency_by_strategy.png)
![tokens_vs_size.png](charts/tokens_vs_size.png)
