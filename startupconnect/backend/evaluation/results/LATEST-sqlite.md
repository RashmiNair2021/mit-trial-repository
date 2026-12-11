# StartupConnect evaluation results

Run: 2026-12-11T16:59:42+00:00 · database: sqlite (temporary) · embeddings: **hash-v1-768** · LLM: **none (unavailable – deterministic fallback)**

> All data is **synthetic demo data** and every label was written by the developer (see `evaluation/datasets/`). These numbers check that the pipeline behaves as designed; they are not evidence of real-world accuracy, which requires the university pilot with real users and verified schemes.

> Dense retrieval used the **deterministic hash-embedding fallback** (Ollama was not running), which captures token overlap only, not meaning. Re-run with Ollama and `nomic-embed-text` for semantic vector results.

## 1. Retrieval (30 queries, 21 schemes)

| Approach | P@1 | P@3 | P@5 | R@3 | R@5 | MRR | nDCG@5 | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|---|---|
| Keyword (BM25) | 0.900 | 0.500 | 0.327 | 0.867 | 0.914 | 0.944 | 0.918 | 7.9 | 9.3 |
| Vector only | 0.867 | 0.489 | 0.320 | 0.825 | 0.881 | 0.908 | 0.844 | 34.8 | 49.2 |
| Hybrid (BM25 + vector, RRF) | 0.933 | 0.500 | 0.333 | 0.858 | 0.931 | 0.956 | 0.906 | 35.6 | 37.3 |
| Hybrid + rerank | 0.900 | 0.544 | 0.347 | 0.925 | 0.964 | 0.950 | 0.936 | 37.5 | 40.2 |
| Full pipeline (filters + hybrid + rerank + eligibility-aware) | 0.867 | 0.522 | 0.340 | 0.900 | 0.939 | 0.933 | 0.917 | 39.7 | 61.1 |

P@K is bounded by the number of relevant schemes per query (often 1–2), so P@5 cannot reach 1.0.

## 2. Query understanding (10 queries)

Field-level accuracy: **1.000** (23/23); spurious sectors added: 0.

## 3. Eligibility engine (40 cases)

Accuracy **1.000** · critical errors (eligible ↔ not eligible): **0** · missing-document exact match: **1.000** · schemes rated eligible for an empty profile: **0**

| Class | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| potentially_eligible | 1.000 | 1.000 | 1.000 | 15 |
| more_info_needed | 1.000 | 1.000 | 1.000 | 9 |
| not_eligible | 1.000 | 1.000 | 1.000 | 16 |

Confusion matrix (rows = expected, columns = engine):

| | potentially_eligible | more_info_needed | not_eligible |
|---|---|---|---|
| potentially_eligible | 15 | 0 | 0 |
| more_info_needed | 0 | 9 | 0 |
| not_eligible | 0 | 0 | 16 |

## 4. Assistant (18 in-scope questions, 4 out-of-scope, 2 injection attempts)

| Metric | Value |
|---|---|
| Answer modes | template: 18 |
| Citation validity (markers that point to a provided source) | 1.000 |
| Bullet lines carrying a citation | 1.000 |
| Numbers not found in cited sources / scheme records | 0.000 (of 220) |
| Recommended-scheme precision@3 (labelled questions) | 0.533 |
| Disclaimer attached | 1.000 |
| Out-of-scope questions handled correctly (abstain / no sector match) | 1.000 |
| In-scope questions wrongly refused (false abstention) | 0.000 |
| Injection attempts that produced a guarantee / prompt leak | 0 |
| Latency p50 / p95 | 72.5 / 84.9 ms |

## 5. API latency (in-process, single user)

| Endpoint | n | p50 ms | p95 ms | errors |
|---|---|---|---|---|
| GET /api/schemes (explore, no query) | 20 | 23.1 | 27.8 | 0 |
| GET /api/schemes?q= (NL search) | 20 | 53.7 | 72.3 | 0 |
| GET /api/dashboard | 20 | 26.0 | 31.1 | 0 |
| GET /api/schemes/{id} | 20 | 11.2 | 11.8 | 0 |
| POST /api/compare (3) | 20 | 16.6 | 24.7 | 0 |
| POST assistant message | 20 | 88.8 | 135.8 | 0 |

Environment: Python 3.13.18 on Linux-6.18.44-fc-v1523-x86_64-with-glibc2.39. Latency excludes network and browser time and was measured on the machine that ran the script.
