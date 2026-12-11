# StartupConnect — administrator and reviewer manual

## Roles

| Role | Can do |
|---|---|
| `user` | Everything in the user manual |
| `institution_admin` | View aggregated, consent-based analytics for their own institution (groups smaller than 3 are suppressed). They **cannot** see individual users' projects |
| `reviewer` | Work the verification queue (approve / request changes / reject), view sources and monitoring |
| `admin` | Everything: schemes, sources, uploads, jobs, rule tester, users and roles, audit log, ranking weights |

The admin console (`/admin`) shows only the tabs your permissions allow. Create the first admin in production with
`python -m app.seed.create_user --email … --role admin`; see [DEPLOYMENT.md](../DEPLOYMENT.md).

## The trust workflow: nothing is published automatically

```
Collect → Check official source → Verify details → Publish → Monitor changes → Update or retire
```

1. **Collect.** Data comes from:
   - **Sources**: registered official URLs that are fetched politely;
   - **Upload**: a PDF or HTML guideline you downloaded yourself;
   - **Schemes → New**: manual entry.
2. **Extract.** The pipeline extracts text and proposes structured fields: name, organisation, deadline, funding,
   sectors, stages, eligibility rules and documents. Each extracted field carries an **evidence quote** from the
   document. Documents are stored by SHA-256 hash; identical content is never stored twice, and possible duplicate
   schemes are flagged.
3. **Verify (Review tab).** Every extraction becomes a *verification request*. The reviewer compares the proposal
   with the evidence and, for updates, the **diff** against the current version. The reviewer edits the payload if
   needed, then chooses:
   - **Approve**: publishes a new scheme version;
   - **Request changes**;
   - **Reject**: a reason is required.
4. **Publish.** Approval creates an immutable scheme version (shown to users under *Version history*), re-indexes
   the scheme for search, and notifies users who saved it if key facts such as the deadline changed.
5. **Monitor.** Scheduled source checks compare content hashes; a change creates a **change alert** and a new
   verification request. **Monitoring → Expired** lists schemes past their deadline.
6. **Update or retire.** Edit the scheme (which goes back through review) or set it to *archived*.

## Sources tab: responsible collection

- Register only **official** pages: ministry, state agency, incubator or export-council sites. Record their
  terms-of-use notes.
- **Check robots.txt** before enabling a source. If robots.txt disallows access, or cannot be read, the source is
  blocked. The crawler identifies itself with `SC_CRAWLER_USER_AGENT` and waits at least 5 seconds between requests.
- The crawler **never** logs in, never bypasses authentication and never solves CAPTCHAs. A page behind a login or
  CAPTCHA is reported as blocked; use **Upload** with a document you obtained legitimately instead.
- New sources are inactive until an administrator verifies the URL and the site's terms.

## Schemes tab

List, search and edit schemes. The editor exposes the structured fields, and the JSON fields for **eligibility
rules**, required documents and funding details. Saving creates a draft; **Submit for review** puts it in the
queue, and only an approved review publishes it. Published schemes can be **archived**, **retired** (closed for good),
**restored** from the archive, or sent back for **re-verification**. All of these actions are audited.

### Eligibility rule format

Each rule is an object with these fields:
- `rule_key`;
- `label`: shown to users;
- `kind`: `eligibility` (must be satisfied) or `exclusion` (must not match);
- `mandatory`;
- `expression`: a JSON tree combining `all` / `any` / `not` with leaves `{ "fact": …, "op": …, "value": … }`.

Facts are profile and project fields such as `applicant_type`, `state`, `stage`, `sectors`,
`has_institutional_affiliation` and `funding_requirement_inr`. Operators include `eq`, `in`, `intersects`,
`is_true` and numeric comparisons. Evaluation is three-valued: a missing fact gives **unknown**, which makes the
result *More Information Needed*, never *Not Eligible*, and creates a follow-up question for the user. Example:

```json
{"rule_key": "applicant", "label": "Applicant is a currently enrolled student", "kind": "eligibility",
 "mandatory": true, "expression": {"fact": "applicant_type", "op": "eq", "value": "student"}}
```

**Rule tester tab**: paste rules and a sample profile, then see per-criterion results before publishing.

## Monitoring tab

- **Changes**: alerts from source checks.
- **Expired**: schemes past their deadline.
- **Logs**: ingestion runs with status, for example `blocked_robots` or `captcha_detected`.
- **Outbox**: every email the system tried to send, including verification and reminders. When SMTP is not
  configured, this is the only place emails appear.

## Overview tab and jobs

System analytics: users, searches, popular sectors and scheme coverage. Background jobs can be started manually:

- **Run notification cycle**: deadline reminders and digests (normally hourly via Celery beat or the in-process
  scheduler).
- **Run due sources**: fetch sources whose check interval has elapsed.
- **Rebuild search index**: re-chunk and re-embed all published schemes. Run it after changing the embedding
  model.

## People tab

- **Users**: change roles, deactivate accounts.
- **Audit log**: every administrative action with actor, time and details.
- **Ranking weights**: adjust the seven recommendation weights. The defaults are 35/20/15/10/10/5/5, and changes
  are audited.

## Demo vs production data

Demo schemes are flagged `is_demo`, named "Demo …" and linked to example.org. In `SC_DATA_MODE=production` they are
hidden from users. Never edit a demo record into a "real-looking" scheme: real schemes must come from official
sources through the workflow above.
