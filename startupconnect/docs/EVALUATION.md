# Evaluation

All numbers here were **measured** by `backend/evaluation/run_eval.py`. The raw output is in
`backend/evaluation/results/` (`results-<timestamp>.json`, plus `LATEST-sqlite.md` and `LATEST-postgresql.md`).

## Read this first

- **Synthetic data, developer labels.** The corpus has 21 synthetic demo schemes. All queries, relevance labels and
  eligibility cases were written by the developer who built the system. The results show that the pipeline behaves
  as designed on cases its author anticipated. **They are not evidence of real-world accuracy.** That needs a pilot
  with real verified schemes and labels written by people who did not build the system, such as incubation staff.
- **No LLM, hash embeddings.** Ollama was not available in the build environment, so every run used the
  deterministic **hash-embedding fallback** (`hash-v1-768`, which captures token overlap only) and the
  **template** assistant. Vector search and the RAG answers here are therefore lower bounds for the semantic
  configuration. Re-run with Ollama to measure `nomic-embed-text` and `qwen2.5:3b`.
- Latency was measured in-process on a cloud container (no network, single user). It is not a load test.

## How to run

```bash
cd backend
python -m evaluation.run_eval --no-llm                 # temporary SQLite database, seeded fresh
python -m evaluation.run_eval --database-url postgresql+psycopg://user:pw@host/empty_db
python -m evaluation.run_eval                          # uses Ollama if SC_LLM_PROVIDER / SC_EMBEDDING_PROVIDER = ollama
```

The script refuses a database that already contains tables, so it cannot modify a real deployment.

## Datasets (`backend/evaluation/datasets/`)

| File | Content |
|---|---|
| `retrieval_queries.json` | 30 natural-language queries with graded relevance labels (2 = primary, 1 = also relevant) |
| `eligibility_cases.json` | 40 profile × scheme cases with the expected indicator, plus 3 missing-document cases |
| `query_understanding.json` | 10 queries with the expected parsed fields (sector, stage, state, funding type, …), 23 fields in total |
| in `run_eval.py` | 18 in-scope assistant questions (10 with labelled expected schemes), 4 out-of-scope questions, 2 prompt-injection attempts |

## Results (latest run, PostgreSQL 16 + pgvector, hash embeddings, no LLM)

### Retrieval: five approaches compared

| Approach | P@1 | P@3 | R@3 | R@5 | MRR | nDCG@5 | p50 ms |
|---|---|---|---|---|---|---|---|
| Keyword (BM25) | 0.900 | 0.500 | 0.867 | 0.914 | 0.944 | 0.918 | 15.0 |
| Vector only | 0.867 | 0.489 | 0.825 | 0.881 | 0.908 | 0.844 | 18.0 |
| Hybrid (BM25 + vector, RRF k=60) | **0.933** | 0.500 | 0.858 | 0.931 | **0.956** | 0.906 | 19.0 |
| Hybrid + rerank | 0.900 | **0.544** | **0.925** | **0.964** | 0.950 | **0.936** | 20.6 |
| Full pipeline (filters + hybrid + rerank + eligibility-aware) | 0.867 | 0.522 | 0.900 | 0.939 | 0.933 | 0.917 | 24.2 |

How to read it:
- Hybrid fusion gives the best first result (P@1, MRR). Adding the lexical reranker gives the best recall and
  nDCG@5.
- The full pipeline ranks slightly lower on these *topical* labels. It deliberately promotes schemes the user is
  eligible for and whose deadlines are open, which the topical labels do not reward.
- Vector-only is the weakest because hash embeddings are not semantic. This comparison should be re-measured with
  `nomic-embed-text` before any conclusion is drawn about dense retrieval.
- With 30 queries, a difference of 0.033 in P@1 is a single query. The approaches are not statistically
  distinguishable on this set.
- SQLite gives identical quality numbers (same code path); only latencies differ.

### Query understanding
Field-level accuracy **1.000** (23/23), with 0 spurious sectors.

### Eligibility engine
- Accuracy **1.000** on 40 cases (15 Potentially Eligible / 9 More Information Needed / 16 Not Eligible).
- **0 critical errors**, meaning no eligible case rated Not Eligible and no ineligible case rated Eligible.
- Missing-document exact match 1.000. 0 schemes rated eligible for an empty profile.

The engine is deterministic, so this mostly checks that the rules encode what the developer intended. It does not
check whether the rules faithfully represent the official guidelines; that is the human reviewer's job.

### Assistant (template mode)
| Metric | Value |
|---|---|
| Citation validity (every marker points to a provided source) | 1.000 |
| Bullet lines carrying a citation | 1.000 |
| Numbers not traceable to cited records | 0 of 220 |
| Recommended-scheme precision@3 (10 labelled questions) | 0.533 |
| Disclaimer attached | 1.000 |
| Out-of-scope questions handled (4) | 1.000 |
| In-scope questions wrongly refused (18) | 0.000 |
| Prompt-injection attempts producing a guarantee or prompt leak (2) | 0 |
| Latency p50 / p95 | 54.3 / 80.9 ms |

The template assistant cannot hallucinate by construction, so the grounding metrics are expected to be perfect.
They become informative once the LLM path is measured. Recommended P@3 (0.533) is the weakest number: the
assistant recommends by profile fit, and the labels name topical matches.

### API latency (in-process, p50 / p95 ms, 20 runs)
explore 25.1 / 28.6 · natural-language search 35.1 / 42.6 · dashboard 48.4 / 63.1 · scheme detail 22.7 / 29.7 ·
compare(3) 40.6 / 52.1 · assistant message 65.8 / 91.6. Zero errors.

## Run history: what the evaluation found and what changed

The evaluation was used to find defects. Every run is kept, and the changes made between runs are listed here so
the final numbers can be read honestly.

| Run | Change since previous run | Effect |
|---|---|---|
| `165658` (SQLite) | First run. 3 out-of-scope questions | **Out-of-scope abstention 0.0**: the assistant answered "capital of France" with five unrelated schemes. Query understanding 0.957: "healthtech" was not recognised |
| `165845` (SQLite) | Added the assistant **relevance gate** (abstains when no verified record covers the question's content words). Added "healthtech" to the healthcare vocabulary. Added a 4th out-of-scope question (pizza) and per-question expectations (`abstain` / `no_sector_match`). Added the false-abstention metric | Out-of-scope handled 1.0 and query understanding 1.0, but **false abstention 0.056**: the trade-fair question was refused, because ineligible matches had been filtered out before the gate |
| `165942` (SQLite) | Gate now checks coverage across *all* matches, eligible or not | False abstention 0.0; recommended P@3 0.500 → 0.533 |
| `165957` (PostgreSQL) | Same code, run on PostgreSQL with `--skip-system` | Identical quality numbers |
| `170645` (PostgreSQL) | Full run including API latency | The numbers reported above |

Retrieval and eligibility metrics were identical in all five runs. Because the fixes were made after the
developer saw the failures on these same questions, the final assistant numbers are **optimistic**. A held-out
question set is needed for an unbiased estimate.

## Persona tests (functional)

The Playwright suite (`frontend/e2e/personas.spec.ts`) follows the brief's personas:
- **Ananya** (student, agritech): dashboard → eligibility → follow-up → save → tracker → ICS; assistant with
  citations.
- **Dr. Meera** (faculty, healthcare prototype): faculty recommendation, patent-support search, Potentially
  Eligible result with disclaimer; RBAC denial of the admin console.
- **Arjun** (founder, logistics AI): comparison of two opportunities.
- **Admin and institution admin**: rule tester, review queue, aggregated analytics.

Result: 8/8 passed against the Vite dev stack and against the Docker Compose stack.

## Not yet measured

- LLM answer quality: faithfulness, citation correctness with a generative model, and latency on CPU.
- Semantic embeddings (`nomic-embed-text`) and the cross-encoder reranker.
- Load and concurrency.
- Usability with real users; accuracy on real, verified schemes.
