# Known limitations

Stated plainly so nobody relies on something that has not been verified.

## Not verified in the build environment

- **Ollama path untested end to end.** The LLM and `nomic-embed-text` code paths are implemented, but Ollama could
  not run in the build container. Everything was tested and evaluated with the hash-embedding fallback and template
  answers.
- **Windows not tested.** The Docker and native instructions follow standard practice but were executed on Linux
  only.
- **Cross-encoder reranker** (`SC_RERANKER=cross-encoder`, from the optional requirements) is implemented but not
  evaluated.

## Quality limits

- **Hash embeddings are not semantic.** In fallback mode, "vector" search matches tokens, not meaning. Synonyms are
  covered only by the query parser's vocabulary.
- **Evaluation is small and self-labelled**: 30 retrieval queries, 40 eligibility cases and 18 assistant questions,
  all over 21 synthetic schemes and all written by the developer. The assistant fixes were made after seeing
  failures on the same questions. See [EVALUATION.md](EVALUATION.md).
- **Field extraction from documents is heuristic** (pattern-based, LLM-assisted when available). It proposes values
  with evidence quotes, but a reviewer must check every field. Scanned PDFs (images) are not OCR'd.
- **Query understanding is vocabulary-based.** Unknown sector words are missed until they are added to
  `core/vocab.py`, as "healthtech" was.
- **The assistant relevance gate** uses keyword coverage (threshold 0.6). Unusual phrasings of in-scope questions may
  be refused, and paraphrases of out-of-scope questions may slip through.

## Engineering limits

- **The rate limiter is in-memory and per process.** It resets on restart and does not share state across
  replicas; idle keys are pruned every minute. Move it to Redis before scaling out.
- **No server-side session list.** Tokens are stateless JWTs that are valid until they expire (120 minutes by
  default). Deactivating an account or changing its password invalidates existing tokens, but a user cannot sign out
  one specific other device without changing the password.
- **Retention periods are configured but not enforced** by an automated purge job yet.
- **`alembic check` on SQLite** reports the PostgreSQL-only HNSW index as missing. This is expected; SQLite is for
  development and tests only.
- **Changing the embedding model** requires running *Rebuild search index*. Until then, vector search returns
  nothing for the new model, and keyword search still works.
- **Email delivery** depends on the operator's SMTP. Without it, emails appear only in the admin outbox.
- **Accessibility:** semantic HTML, labels, focus styles and a table view for charts are in place. No formal WCAG
  audit has been performed.
- **Single language** (English).
