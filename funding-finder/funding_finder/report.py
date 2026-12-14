"""Terminal output and saved reports (JSON + Markdown)."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .models import Decision

ICON = {"ELIGIBLE": "✅", "NEEDS REVIEW": "🟡", "NOT ELIGIBLE": "❌"}
MARK = {"PASS": "✔", "FAIL": "✘", "UNKNOWN": "?"}


def _amount(d: Decision) -> str:
    o = d.opportunity
    return f"{o.amount_max:,.0f} {o.currency}" if o.amount_max else "—"


def print_summary(decisions: list[Decision], show_rejected: bool = False, verbose: bool = False) -> None:
    counts = {v: sum(1 for d in decisions if d.verdict == v) for v in ICON}
    print(f"\nChecked {len(decisions)} opportunities: "
          + ", ".join(f"{ICON[v]} {n} {v.lower()}" for v, n in counts.items()))
    for i, d in enumerate(decisions, 1):
        if d.verdict == "NOT ELIGIBLE" and not show_rejected:
            continue
        o = d.opportunity
        print(f"\n{i:>2}. {ICON[d.verdict]} {d.verdict}  —  {o.title[:110]}")
        print(f"    {o.source} | deadline: {o.deadline or '—'} | up to: {_amount(d)} | "
              f"keywords: {', '.join(o.matched_keywords) or '—'}")
        print(f"    {o.url}")
        shown = [r for r in d.results if verbose or r.outcome != "PASS"]
        passed_hard = sum(1 for r in d.results if r.severity == "hard" and r.outcome == "PASS")
        if not verbose:
            print(f"      ✔ {passed_hard} hard rule(s) passed")
        for r in shown:
            print(f"      {MARK[r.outcome]} [{r.severity}] {r.description}: {r.reason}")
    if not show_rejected and counts["NOT ELIGIBLE"]:
        print(f"\n({counts['NOT ELIGIBLE']} not-eligible results hidden; use --show-rejected to list them)")


def save(decisions: list[Decision], query: dict, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    jpath = out_dir / f"funding-{stamp}.json"
    mpath = out_dir / f"funding-{stamp}.md"
    jpath.write_text(json.dumps({"query": query, "results": [d.to_dict() for d in decisions]},
                                indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [f"# Funding search — {datetime.now():%d %b %Y %H:%M}", ""]
    if query.get("language"):
        lines.append(f"**Spoken language:** {query['language']}  ")
    if query.get("original") and query.get("original") != query.get("english"):
        lines.append(f"**You said:** {query['original']}  ")
    lines += [f"**Request (English):** {query.get('english', '')}  ",
              f"**Keywords:** {', '.join(query.get('keywords', []))}", ""]
    lines += ["| # | Verdict | Opportunity | Source | Deadline | Up to |", "|---|---|---|---|---|---|"]
    for i, d in enumerate(decisions, 1):
        o = d.opportunity
        title = o.title.replace("|", "/")[:100]
        lines.append(f"| {i} | {ICON[d.verdict]} {d.verdict} | [{title}]({o.url}) | {o.source} | "
                     f"{o.deadline or '—'} | {_amount(d)} |")
    lines.append("")
    for i, d in enumerate(decisions, 1):
        lines += [f"## {i}. {d.opportunity.title}", "", f"{ICON[d.verdict]} **{d.verdict}**", ""]
        lines += [f"- {MARK[r.outcome]} *{r.severity}* — {r.description}: {r.reason}" for r in d.results]
        lines.append("")
    mpath.write_text("\n".join(lines), encoding="utf-8")
    return jpath, mpath
