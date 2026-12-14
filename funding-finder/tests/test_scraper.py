import functools
import http.server
import threading
from datetime import date
from pathlib import Path

import pytest

from funding_finder.scraper import Fetcher, collect

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def server():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(FIXTURES))
    handler.log_message = lambda *a, **k: None
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_html_listing_end_to_end(server, tmp_path, monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    fetcher = Fetcher(tmp_path, delay=0)
    src = {"name": "Local", "type": "html_listing", "url": f"{server}/listing.html", "default_countries": ["india"]}
    opps = collect([src], ["healthcare", "startup"], fetcher)
    by_title = {o.title: o for o in opps}
    assert set(by_title) == {"Call for proposals: AI in Healthcare", "Grant scheme for agriculture startups"}

    ai = by_title["Call for proposals: AI in Healthcare"]
    assert ai.deadline == date(2027, 3, 15)
    assert ai.amount_max == 4_000_000
    assert {"researcher", "university"} <= ai.applicant_types
    assert ai.countries == {"india"}
    assert ai.matched_keywords == ["healthcare"]

    agri = by_title["Grant scheme for agriculture startups"]
    assert agri.deadline == date(2027, 2, 1)
    assert agri.regions == {"punjab"}
    assert agri.org_age_max_years == 5


def test_offline_uses_cache_only(server, tmp_path, monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    src = {"name": "Local", "type": "html_listing", "url": f"{server}/listing.html"}
    online = collect([src], ["healthcare"], Fetcher(tmp_path, delay=0))
    offline = collect([src], ["healthcare"], Fetcher(tmp_path, delay=0, offline=True))
    assert [o.to_dict() for o in online] == [o.to_dict() for o in offline]
    assert collect([src], ["healthcare"], Fetcher(tmp_path / "empty", offline=True)) == []
