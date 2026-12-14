# Funding Finder

A desktop command-line app that runs on your own computer:

1. **Listens** — you speak your request in any language (Hindi, Marathi, Tamil, English, Spanish, …).
2. **Understands** — Whisper speech recognition runs locally and translates the request into English.
3. **Extracts key terms** — rule-based keyword extraction (no AI guessing): sectors, applicant type, place.
4. **Searches & scrapes** — funding portals listed in `config/sources.yaml` (HTML pages, PDFs, RSS, the grants.gov API).
5. **Reads each call** — regular expressions pull out deadline, amount, who can apply, country/state, age limits, women-only, organisation-age limits.
6. **Decides deterministically** — the rules in `config/rules.yaml` compare each call with *your* profile in `config/profile.yaml` and give **ELIGIBLE**, **NOT ELIGIBLE** or **NEEDS REVIEW**, with the reason for every rule.

Same inputs → same answer, every time. Every verdict can be traced to a rule and a sentence in the call.

```
 voice ──► Whisper (local) ──► English text ──► keywords ──► scrapers ──► fact extraction ──► rule engine ──► report
            any language                        + profile hints          (HTML/PDF/RSS/API)   (regex)       (YAML rules)
```

## Install

Python 3.10 or newer.

```bash
cd funding-finder
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

The first voice run downloads the Whisper model (`small` ≈ 470 MB); after that, speech recognition works offline.
On Linux, the microphone library also needs PortAudio: `sudo apt install libportaudio2`.

## Run

Speak into the microphone (press Enter when you are done):

```bash
python -m funding_finder
```

Other ways in:

```bash
python -m funding_finder --audio my_request.m4a            # a recording
python -m funding_finder --language mr                     # tell Whisper it's Marathi
python -m funding_finder --model medium                    # better accuracy for non-English speech
python -m funding_finder --text "AI grants for healthcare research"
```

Try it without internet on the bundled (fictional) sample calls:

```bash
python -m funding_finder --sources config/sources.demo.yaml --today 2027-01-10 --text "research grants for AI in healthcare"
```

Useful options: `--show-rejected` (also list NOT ELIGIBLE calls), `--source "DST calls for proposals"` (one source only),
`--keywords "ai,healthcare"` (skip extraction), `--offline` (cached pages only), `-v` (show every rule).
Reports are saved as Markdown and JSON in `reports/`.

## Set it up for you

* **`config/profile.yaml`** — who you are: applicant type (researcher, startup, student, …), country, state, sectors,
  age, organisation founding year, minimum award, exchange rates. Empty fields make related rules answer NEEDS REVIEW
  instead of guessing. Things you say (e.g. "for my startup in Pune") fill empty fields; turn that off with `--no-hints`.
* **`config/rules.yaml`** — the decision rules. Each rule has an operator, `severity` (`hard` decides the verdict,
  `soft` only ranks) and `when_unspecified` (what to answer if the call doesn't say). Add, remove or loosen rules here.
* **`config/sources.yaml`** — where to search. Add your university research office, state startup portals, foundation
  pages, etc. as `html_listing` sources. Government sites change their layout often: if a source returns nothing,
  open its URL in a browser and update it.
* **`funding_finder/vocab.py`** — the vocabulary of applicant types, sectors, countries and states with their synonyms.

## How the decision works

| Rule | Severity | Fails when |
|---|---|---|
| deadline | hard | the deadline has passed |
| applicant_type | hard | the call names applicant types and none is yours |
| country / region | hard | the call is limited to other countries / states |
| women_only | hard | the call is for women-led applicants and your profile isn't |
| max_age / min_age | hard | your age is outside the stated limits |
| org_age | hard | your organisation is older than allowed |
| amount | soft | the maximum award is below your minimum |
| sector | soft | the call's topics don't overlap yours |

Verdict: any hard **FAIL** → NOT ELIGIBLE · otherwise any hard **UNKNOWN** → NEEDS REVIEW · otherwise ELIGIBLE.

Extraction is pattern-based, so it can miss facts that are written unusually or only appear in images. NEEDS REVIEW
means "the call didn't say clearly — read it yourself". Always read the official guidelines before applying.

## Scraping etiquette

The scraper identifies itself, obeys `robots.txt`, waits between requests to the same site and caches pages for
24 hours (`cache_hours`). Check each site's terms of use before adding it.

## Tests

```bash
pip install pytest
python -m pytest
```
