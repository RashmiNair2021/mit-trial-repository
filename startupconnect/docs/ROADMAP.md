# Roadmap

Aligned with the PDF's five implementation phases (p.14).

| PDF phase | Status in this repository |
|---|---|
| 1. Build a verified scheme repository | **Done (tooling).** Ingestion, verification, versioning and monitoring are built. Real data entry has not started |
| 2. Develop search and eligibility assessment | **Done.** Hybrid retrieval, deterministic engine, evaluation harness |
| 3. Add personalised recommendations and alerts | **Done.** Ranking, reminders, notifications, calendar, tracker, assistant |
| 4. Launch the prototype in the university | **Next** (see below) |
| 5. Expand across India and selected regions abroad | Later |

## Next: pilot readiness (phase 4)

1. Legal and privacy review (DPDP Act); privacy notice; grievance officer; retention purge job.
2. Enter and verify an initial set of 30–50 real schemes from official sources with the admin workflow.
3. Enable Ollama on the pilot server, re-index, and re-run the evaluation with semantic embeddings and the LLM.
4. Build a held-out evaluation set labelled by incubation-cell staff; add a usability study with the three persona
   groups.
5. Operations: TLS, backups, monitoring/alerting, SMTP, `SC_REQUIRE_EMAIL_VERIFICATION=true`.
6. Security review (OWASP ASVS L1); a server-side session list ("sign out other devices"); move the rate limiter to Redis.
7. A formal WCAG 2.1 AA accessibility audit.

## Later (phase 5 and beyond)

- Indian-language UI and query understanding (Hindi, Marathi, …), with multilingual embeddings.
- OCR for scanned guidelines; better structured extraction with reviewer feedback loops.
- Institution-level features: cohort programmes, mentor matching, internal calls.
- Saved-search alerts and a weekly digest.
- More sources: state startup portals, export councils, international programmes, each subject to its terms of use.
- Horizontal scaling: multiple API replicas, separate ingestion workers, a read replica.
- Optional hosted-LLM provider, gated by explicit user consent (the consent flow already exists).
