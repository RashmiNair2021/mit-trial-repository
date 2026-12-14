"""Command line entry point.

    python -m funding_finder                     # speak (microphone)
    python -m funding_finder --audio request.m4a # use a recording
    python -m funding_finder --text "AI healthcare grants for startups in Maharashtra"
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

import yaml

from . import report, rules
from .keywords import extract_query
from .scraper import Fetcher, collect

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"


def load_yaml(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def normalise_profile(profile: dict) -> dict:
    p = dict(profile)
    for k in ("applicant_types", "sectors"):
        if isinstance(p.get(k), str):
            p[k] = [p[k]]
        if p.get(k):
            p[k] = [str(x).lower() for x in p[k]]
    for k in ("country", "region"):
        if isinstance(p.get(k), str):
            p[k] = p[k].lower().replace(" ", "_")
    if p.get("founded_year") and p.get("org_age_years") is None:
        p["org_age_years"] = date.today().year - int(p["founded_year"])
    if p.get("birth_year") and p.get("age") is None:
        p["age"] = date.today().year - int(p["birth_year"])
    return p


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="funding-finder",
                                 description="Speak a funding request in any language; get funding calls "
                                             "checked against your eligibility rules.")
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--text", help="type the request instead of speaking it")
    src.add_argument("--audio", type=Path, help="audio file to transcribe instead of the microphone")
    ap.add_argument("--language", help="spoken language code (hi, mr, ta, bn, es, ...); default: auto-detect")
    ap.add_argument("--model", default="small",
                    help="Whisper model: tiny, base, small, medium, large-v3 (bigger = more accurate, slower)")
    ap.add_argument("--max-seconds", type=float, default=30, help="longest microphone recording")
    ap.add_argument("--profile", type=Path, default=CONFIG / "profile.yaml")
    ap.add_argument("--sources", type=Path, default=CONFIG / "sources.yaml")
    ap.add_argument("--rules", type=Path, default=CONFIG / "rules.yaml")
    ap.add_argument("--source", action="append", dest="only", help="search only this source (repeatable)")
    ap.add_argument("--keywords", help="comma-separated keywords; skips keyword extraction")
    ap.add_argument("--no-hints", action="store_true",
                    help="don't fill empty profile fields from what you said")
    ap.add_argument("--yes", "-y", action="store_true", help="don't ask to confirm the keywords")
    ap.add_argument("--offline", action="store_true", help="use only cached pages; make no web requests")
    ap.add_argument("--today", type=date.fromisoformat, help="evaluate deadlines as of this date (YYYY-MM-DD)")
    ap.add_argument("--min-relevance", type=int, default=1,
                    help="drop calls that mention fewer of your keywords than this (default 1)")
    ap.add_argument("--show-rejected", action="store_true", help="also list NOT ELIGIBLE calls")
    ap.add_argument("--out", type=Path, default=ROOT / "reports", help="folder for JSON/Markdown reports")
    ap.add_argument("-v", "--verbose", action="store_true")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, format="%(levelname)s %(message)s")

    profile = normalise_profile(load_yaml(args.profile))
    rule_list = load_yaml(args.rules).get("rules", [])
    rules.validate_rules(rule_list)
    sources_cfg = load_yaml(args.sources)

    # 1. Voice / text → English request
    query_info: dict = {}
    if args.text:
        english = args.text
    else:
        from . import voice
        audio = args.audio if args.audio else voice.record(args.max_seconds)
        if not args.audio:
            args.out.mkdir(parents=True, exist_ok=True)
            voice.save_wav(audio, args.out / "last-request.wav")
        print("📝  Transcribing...")
        t = voice.transcribe(audio, model_size=args.model, language=args.language)
        english = t.english
        query_info.update(language=f"{t.language} ({t.language_probability:.0%})", original=t.original)
        print(f"    Language detected: {t.language} ({t.language_probability:.0%})")
        if t.original and t.original != t.english:
            print(f"    You said:  {t.original}")
    print(f"    Request:   {english}")
    if not english.strip():
        print("Nothing was heard. Try again closer to the microphone.", file=sys.stderr)
        return 1

    # 2. Key terms
    q = extract_query(english)
    keywords = [k.strip().lower() for k in args.keywords.split(",")] if args.keywords else q.keywords
    print(f"🔑  Keywords:  {', '.join(keywords)}")
    if not args.yes and not args.keywords and sys.stdin.isatty():
        edited = input("    Press Enter to search, or type your own comma-separated keywords: ").strip()
        if edited:
            keywords = [k.strip().lower() for k in edited.split(",") if k.strip()]
    if not keywords:
        print("No keywords found in the request.", file=sys.stderr)
        return 1

    if not args.no_hints:
        filled = {k: v for k, v in q.profile_hints().items() if not profile.get(k)}
        if filled:
            print(f"    Added to profile from your request: {filled}")
            profile.update(normalise_profile(filled))

    # 3. Scrape
    print("🌐  Searching funding sources...")
    fetcher = Fetcher(Path(sources_cfg.get("cache_dir", "~/.cache/funding_finder")).expanduser(),
                      cache_hours=sources_cfg.get("cache_hours", 24),
                      delay=sources_cfg.get("delay_seconds", 1.5),
                      offline=args.offline)
    opps = collect(sources_cfg.get("sources", []), keywords, fetcher, base_dir=args.sources.parent,
                   only=set(args.only) if args.only else None)
    relevant = [o for o in opps if o.relevance >= args.min_relevance]
    print(f"    {len(opps)} calls found, {len(relevant)} mention your keywords.")

    # 4. Rules
    decisions = rules.rank([rules.evaluate(o, profile, rule_list, today=args.today) for o in relevant])
    report.print_summary(decisions, show_rejected=args.show_rejected, verbose=args.verbose)

    query_info.update(english=english, keywords=keywords)
    j, m = report.save(decisions, query_info, args.out)
    print(f"\n📄  Report saved: {m}\n               {j}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
