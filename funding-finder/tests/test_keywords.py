from funding_finder.keywords import extract_query, relevance


def test_keywords_prefer_phrases_and_drop_fillers():
    q = extract_query("I am looking for funding for my startup working on artificial intelligence in healthcare")
    assert q.keywords == ["startup", "working", "artificial intelligence", "healthcare"]
    assert q.applicant_types == {"startup"}
    assert q.sectors == {"ai", "healthcare"}


def test_profile_hints():
    q = extract_query("Grants for women entrepreneurs in Pune, India for agritech")
    hints = q.profile_hints()
    assert hints["woman_led"] is True
    assert hints["region"] == "maharashtra"
    assert hints["country"] == "india"


def test_deterministic():
    text = "Need research grant for climate change and water in Tamil Nadu"
    assert extract_query(text).keywords == extract_query(text).keywords


def test_relevance_uses_synonyms():
    assert relevance("We fund start-ups using machine learning", ["startup", "ai"]) == ["startup", "ai"]
