"""Tokenisation, domain thesaurus and rule-based query understanding.

The rule-based parser always runs, so structured filter extraction works
without an LLM. When Ollama is available the LLM output is merged in
(see ``query.py``).
"""
from __future__ import annotations

import calendar
import datetime as dt
import re

from app.core.vocab import INDIAN_STATES, SECTORS

STOPWORDS = set("""a an the and or of for to in on at by with from is are am be been being i me my we our you your
it its this that these those which who whom what when where how can could should would will do does did have has
had need needs want wants looking any some all there their them they he she his her as about into than then so
not no yes please tell show find give get also just working work currently""".split())

# Domain thesaurus for query expansion (terminology differs across schemes).
THESAURUS: dict[str, list[str]] = {
    "funding": ["grant", "fund", "financial", "support"],
    "fund": ["grant", "funding"],
    "grant": ["funding", "assistance"],
    "money": ["funding", "grant"],
    "patent": ["ip", "intellectual", "property", "ipr", "filing"],
    "ipr": ["patent", "intellectual", "property"],
    "ip": ["patent", "intellectual", "property"],
    "prototype": ["prototyping", "mvp", "pilot", "proof"],
    "poc": ["proof", "concept", "prototype"],
    "field": ["validation", "pilot", "trial", "testing"],
    "testing": ["validation", "test", "trial", "facility"],
    "validation": ["testing", "pilot", "trial"],
    "poultry": ["livestock", "agriculture", "animal", "farm", "agritech"],
    "livestock": ["agriculture", "animal", "farm", "agritech"],
    "farmer": ["agriculture", "farm", "agritech", "rural"],
    "farmers": ["agriculture", "farm", "agritech", "rural"],
    "soil": ["agriculture", "farm", "agritech"],
    "crop": ["agriculture", "agritech", "farm"],
    "agritech": ["agriculture", "farm"],
    "healthcare": ["health", "medical", "medtech", "clinical"],
    "medical": ["health", "healthcare", "medtech"],
    "medtech": ["health", "healthcare", "medical"],
    "export": ["international", "global", "overseas", "market", "entry"],
    "international": ["global", "overseas", "export", "abroad"],
    "abroad": ["international", "global", "overseas"],
    "global": ["international", "overseas", "export"],
    "expansion": ["scale", "growth", "market"],
    "student": ["students", "undergraduate", "college", "university"],
    "students": ["student", "undergraduate"],
    "faculty": ["professor", "academic", "researcher", "institution"],
    "professor": ["faculty", "academic"],
    "researcher": ["research", "scientist", "academic"],
    "research": ["researcher", "scientific"],
    "commercialisation": ["commercialization", "technology", "transfer", "licensing", "market"],
    "commercialization": ["commercialisation", "technology", "transfer", "licensing"],
    "startup": ["startups", "venture", "company", "founder"],
    "founder": ["startup", "entrepreneur", "founders"],
    "seed": ["early", "startup", "funding"],
    "incubation": ["incubator", "incubate", "pre-incubation"],
    "incubator": ["incubation"],
    "accelerator": ["acceleration", "cohort"],
    "loan": ["debt", "credit", "finance"],
    "equity": ["investment", "investor", "venture"],
    "investment": ["equity", "investor"],
    "hackathon": ["challenge", "competition", "ideation"],
    "challenge": ["hackathon", "competition", "prize"],
    "ai": ["artificial", "intelligence", "machine", "learning"],
    "ml": ["machine", "learning", "ai"],
    "detection": ["diagnosis", "monitoring", "identification"],
    "disease": ["health", "diagnosis"],
    "mentoring": ["mentorship", "mentor", "guidance"],
    "mentorship": ["mentoring", "mentor"],
    "lab": ["laboratory", "infrastructure", "facility"],
    "laboratory": ["lab", "infrastructure"],
    "documents": ["document", "checklist", "required"],
    "deadline": ["closing", "last", "date", "closes"],
    "eligible": ["eligibility", "criteria"],
    "eligibility": ["eligible", "criteria"],
    "dpiit": ["recognition", "recognised", "recognized"],
    "msme": ["small", "enterprise", "medium"],
    "clean": ["energy", "renewable"],
    "solar": ["renewable", "energy", "clean"],
}

TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str, keep_stop: bool = False) -> list[str]:
    toks = TOKEN_RE.findall((text or "").lower())
    out = []
    for t in toks:
        if not keep_stop and (t in STOPWORDS or len(t) < 2):
            continue
        # light stemming
        if len(t) > 5 and t.endswith("ies"):
            t = t[:-3] + "y"
        elif len(t) > 4 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]
        out.append(t)
    return out


def expand_tokens(tokens: list[str], max_per: int = 4) -> list[str]:
    out = list(tokens)
    for t in tokens:
        out += [x for x in THESAURUS.get(t, [])[:max_per]]
    return out


def expand_query(q: str) -> str:
    toks = tokenize(q)
    extra = [x for t in toks for x in THESAURUS.get(t, [])[:3] if x not in toks]
    return " ".join(toks + list(dict.fromkeys(extra)))


def _has(q: str, *pats: str) -> bool:
    return any(re.search(p, q) for p in pats)


def parse_query(q: str, today: dt.date | None = None) -> dict:
    """Extract structured, *soft* filters and facts from a natural-language query."""
    today = today or dt.date.today()
    ql = f" {(q or '').lower()} "
    res: dict = {"applicant_type": None, "state": None, "stage": None, "sectors": [], "support_types": [],
                 "funding_types": [], "scope": None, "closes_before": None, "status": None,
                 "about_dpiit": False, "intent": "search"}

    if _has(ql, r"\bstudents?\b", r"final[- ]year", r"undergrad", r"\bb\.?tech\b", r"\bbe student"):
        res["applicant_type"] = "student"
    elif _has(ql, r"\bfaculty\b", r"\bprofessor\b", r"\blecturer\b", r"\bteacher\b"):
        res["applicant_type"] = "faculty"
    elif _has(ql, r"\bresearchers?\b", r"\bscientists?\b", r"\bph\.?d\b"):
        res["applicant_type"] = "researcher"
    elif _has(ql, r"\bmsme\b", r"small enterprise"):
        res["applicant_type"] = "msme"
    elif _has(ql, r"\bfounders?\b", r"\bmy startup\b", r"\bour startup\b"):
        res["applicant_type"] = "startup_founder"
    elif _has(ql, r"\bentrepreneurs?\b"):
        res["applicant_type"] = "entrepreneur"

    for st in sorted(INDIAN_STATES, key=len, reverse=True):
        if f" {st.lower()}" in ql:
            res["state"] = st
            break

    if _has(ql, r"\bexport", r"international expansion", r"\bglobal\b", r"\babroad\b", r"overseas",
            r"international market"):
        res["stage"] = "global_expansion"
    elif _has(ql, r"\bscale\b", r"\bscaling\b", r"business growth", r"\bcustomers\b", r"\brevenue\b"):
        res["stage"] = "business_growth"
    elif _has(ql, r"\bprototype\b", r"\bprototyping\b", r"field[- ]test"):
        res["stage"] = "prototype"
    elif _has(ql, r"proof of concept", r"\bpoc\b"):
        res["stage"] = "poc"
    elif _has(ql, r"\bincorporat", r"\bseed\b", r"register(ed|ing)? (a |my )?(company|startup)"):
        res["stage"] = "startup_formation"
    elif _has(ql, r"\bidea\b", r"\bideation\b", r"hackathon"):
        res["stage"] = "idea"

    for code, (_, kws) in SECTORS.items():
        if code == "other":
            continue
        for kw in kws:
            if re.search(rf"\b{re.escape(kw)}\b", ql):
                if code not in res["sectors"]:
                    res["sectors"].append(code)
                break
    # 'detection' / 'prediction' alone shouldn't imply AI unless AI words appear
    if "ai_ml" in res["sectors"] and not _has(ql, r"\bai\b", r"artificial", r"machine learning", r"\bml\b",
                                              r"deep learning", r"computer vision", r"\bnlp\b", r"neural"):
        res["sectors"].remove("ai_ml")
    if "social_innovation" in res["sectors"] and not _has(ql, r"social", r"inclusion", r"livelihood"):
        res["sectors"].remove("social_innovation")
    if "edtech" in res["sectors"] and not _has(ql, r"education", r"edtech", r"learning platform", r"school"):
        res["sectors"].remove("edtech")
    if "cybersecurity" in res["sectors"] and not _has(ql, r"cyber"):
        res["sectors"].remove("cybersecurity")

    sup = res["support_types"]
    rules = [
        ("patent_assistance", [r"\bpatent", r"\bipr?\b", r"intellectual property"]),
        ("testing_facilities", [r"field[- ]?test", r"\btesting\b", r"\bvalidation\b", r"test facilit"]),
        ("prototype_funding", [r"prototype"]),
        ("seed_funding", [r"\bseed\b"]),
        ("incubation", [r"incubat"]),
        ("mentorship", [r"mentor"]),
        ("lab_access", [r"\blab\b", r"laborator"]),
        ("business_loans", [r"\bloans?\b", r"\bdebt\b"]),
        ("equity_investment", [r"\bequity\b", r"\binvestors?\b", r"venture capital"]),
        ("market_access", [r"market access", r"\bbuyers\b", r"procurement"]),
        ("international_expansion", [r"\bexport", r"international expansion", r"\bglobal\b", r"\babroad\b",
                                     r"international market", r"overseas"]),
        ("research_grant", [r"research (grant|fund)", r"\bresearch\b.*\bfunding\b"]),
    ]
    for code, pats in rules:
        if _has(ql, *pats) and code not in sup:
            sup.append(code)
    if _has(ql, r"commerciali[sz]") and "patent_assistance" not in sup:
        sup.append("market_access")

    ft = res["funding_types"]
    if _has(ql, r"\bgrants?\b"):
        ft.append("grant")
    if _has(ql, r"\bloans?\b"):
        ft.append("loan")
    if _has(ql, r"\bequity\b", r"\binvestment\b"):
        ft.append("equity")
    if _has(ql, r"hackathon", r"\bprize", r"challenge"):
        ft.append("prize")
    if _has(ql, r"non[- ]financial", r"\bmentor"):
        ft.append("non_financial")

    if _has(ql, r"international (opportunit|programme|program|fund|scheme)", r"accept indian", r"global accelerator"):
        res["scope"] = "international"
    elif _has(ql, r"state (scheme|government|programme)"):
        res["scope"] = "state"
    elif _has(ql, r"central government", r"national scheme", r"government of india"):
        res["scope"] = "national"

    if _has(ql, r"this month", r"closing soon", r"closes soon", r"deadline.*month"):
        last = calendar.monthrange(today.year, today.month)[1]
        res["closes_before"] = dt.date(today.year, today.month, last).isoformat()
        res["status"] = "open"
    elif _has(ql, r"this week"):
        res["closes_before"] = (today + dt.timedelta(days=7)).isoformat()
        res["status"] = "open"
    elif _has(ql, r"\bopen now\b", r"currently open"):
        res["status"] = "open"

    res["about_dpiit"] = bool(_has(ql, r"\bdpiit\b"))

    if _has(ql, r"difference between", r"\bcompare\b", r"\bvs\.?\b", r"versus"):
        res["intent"] = "compare"
    elif _has(ql, r"what documents", r"which documents", r"documents (do|are) (i|we)? ?need", r"checklist"):
        res["intent"] = "documents"
    elif _has(ql, r"am i eligible", r"can (i|students|faculty|we) apply", r"\beligib", r"without dpiit",
              r"qualify"):
        res["intent"] = "eligibility"
    elif _has(ql, r"improve my eligibility", r"what should i do", r"how can i (become|improve)"):
        res["intent"] = "improve"
    elif res["closes_before"]:
        res["intent"] = "deadlines"
    return res
