from datetime import date

from funding_finder.extract import (enrich, extract_deadline, extract_max_amount, extract_org_age_max,
                                    extract_person_age)
from funding_finder.models import Opportunity


def test_deadline_formats():
    assert extract_deadline("Last date for submission: 15th March, 2027") == date(2027, 3, 15)
    assert extract_deadline("Deadline: 01/02/2027") == date(2027, 2, 1)
    assert extract_deadline("Deadline: 01/02/2027", dayfirst=False) == date(2027, 1, 2)
    assert extract_deadline("Applications close on March 5, 2027.") == date(2027, 3, 5)
    assert extract_deadline("Apply by 2027-06-30") == date(2027, 6, 30)
    assert extract_deadline("Released on 1 Jan 2026. Nothing else.") is None


def test_amounts_indian_and_foreign():
    assert extract_max_amount("Grant of up to Rs. 50 lakh") == (5_000_000, "INR")
    assert extract_max_amount("₹1.5 crore support, ₹10 lakh seed") == (15_000_000, "INR")
    assert extract_max_amount("Prize money INR 10,00,000") == (1_000_000, "INR")
    assert extract_max_amount("Awards up to $250,000 and $1.2 million") == (1_200_000, "USD")
    assert extract_max_amount("No money mentioned") == (None, None)


def test_ages():
    assert extract_person_age("Open to researchers below 35 years of age.") == (None, 35)
    assert extract_person_age("Applicants aged 18-30 may apply.") == (18, 30)
    assert extract_person_age("Applicants must be 21 years or above.") == (21, None)
    # Company age must not be read as a person's age
    assert extract_person_age("The startup must be incorporated less than 10 years ago.") == (None, None)
    assert extract_org_age_max("The startup must be incorporated not more than 7 years ago.") == 7
    assert extract_org_age_max("not older than 10 years from the date of incorporation") == 10


def test_enrich_full_call():
    o = Opportunity(title="Seed Fund for Women-led Startups", url="u", source="s",
                    text="This scheme is only for women-led startups in Maharashtra. Grant up to ₹20 lakh. "
                         "Applications close on 15-02-2027.")
    enrich(o, default_countries=["india"])
    assert o.deadline == date(2027, 2, 15)
    assert o.amount_max == 2_000_000
    assert "startup" in o.applicant_types
    assert o.regions == {"maharashtra"}
    assert o.countries == {"india"}
    assert o.women_only is True


def test_enrich_keeps_scraper_values():
    o = Opportunity(title="t", url="u", source="s", text="Deadline: 1 May 2027", deadline=date(2027, 1, 1))
    enrich(o)
    assert o.deadline == date(2027, 1, 1)
