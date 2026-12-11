"""SYNTHETIC DEMONSTRATION DATA – NOT REAL FUNDING OPPORTUNITIES.

Every scheme here is invented for testing and demonstration, mirroring the
illustrative mockups in the StartupConnect concept PDF (pp. 7–9). Names start
with "Demo", organisations are marked "(synthetic)", URLs use the reserved
``example.org`` domain, amounts are illustrative and dates are relative to
the day the seed runs. These records carry ``is_demo=True`` and are hidden
when ``SC_DATA_MODE=production``.
"""
from __future__ import annotations

DEMO_ORGS = [
    ("Demo State Innovation Agency (synthetic)", "DSIA", "state_govt", "state", "Maharashtra"),
    ("Demo National Innovation Council (synthetic)", "DNIC", "central_govt", "national", None),
    ("Demo Global Innovation Network (synthetic)", "DGIN", "international", "international", None),
    ("Demo University Incubation Centre (synthetic)", "DUIC", "university_incubator", "state", "Maharashtra"),
    ("Demo IP Facilitation Cell (synthetic)", "DIPFC", "ip_support", "national", None),
    ("Demo Export Promotion Board (synthetic)", "DEPB", "export_promotion", "national", None),
    ("Demo Southern States Startup Mission (synthetic)", "DSSSM", "state_govt", "state", "Kerala"),
    ("Demo Development Finance Bank (synthetic)", "DDFB", "central_govt", "national", None),
]


def R(key, label, expr, mandatory=True, kind="eligibility"):
    return {"rule_key": key, "label": label, "expression": expr, "mandatory": mandatory, "kind": kind}


def F(fact, op, value=None):
    return {"fact": fact, "op": op, "value": value}


DEMO_SCHEMES: list[dict] = [
    {
        "slug": "agritech-prototype-grant", "name": "Demo Agri-Tech Prototype Grant",
        "org": "Demo State Innovation Agency (synthetic)", "scope": "state", "states": ["Maharashtra"],
        "summary": "Helps innovators in the state field-test agriculture technology prototypes with farmers.",
        "stages": ["poc", "prototype"], "sectors": ["agritech"],
        "applicants": ["student", "individual_innovator", "startup_founder"],
        "support": ["prototype_funding", "testing_facilities"], "categories": ["grant", "infrastructure"],
        "funding_type": "grant", "max": 500000, "min": 50000, "trl": (4, 6), "closes": 40, "opens": -20,
        "rules": [
            R("applicant", "Applicant is a student, individual innovator or early-stage founder",
              F("applicant_type", "in", ["student", "individual_innovator", "startup_founder"])),
            R("state", "Based in Maharashtra", F("state", "in", ["Maharashtra"])),
            R("stage", "Innovation is at proof-of-concept or prototype stage", F("stage", "in", ["poc", "prototype"])),
            R("sector", "Innovation addresses agriculture or allied sectors", F("sectors", "intersects", ["agritech"])),
        ],
        "documents": ["project_proposal", "budget_estimate", "prototype_demo"],
        "procedure": ["Register on the official portal", "Submit proposal, budget and prototype evidence",
                      "Shortlisted applicants present to an expert committee", "Field-testing grant released in tranches"],
    },
    {
        "slug": "student-innovation-fund", "name": "Demo Student Innovation Fund",
        "org": "Demo National Innovation Council (synthetic)", "scope": "national",
        "summary": "Small grants and mentoring for student teams building early prototypes in any sector.",
        "stages": ["idea", "poc", "prototype"], "sectors": [], "applicants": ["student"],
        "support": ["prototype_funding", "mentorship"], "categories": ["grant", "mentorship"],
        "funding_type": "grant", "max": 200000, "trl": (1, 6), "closes": 25, "opens": -30,
        "rules": [
            R("applicant", "Applicant is a currently enrolled student", F("applicant_type", "eq", "student")),
            R("affiliation", "Applicant is affiliated with a recognised institution",
              F("has_institutional_affiliation", "is_true")),
            R("age", "Applicant is 30 years old or younger", F("age", "lte", 30), mandatory=False),
        ],
        "documents": ["student_id", "institution_endorsement", "project_proposal"],
        "procedure": ["Obtain an endorsement from your institution", "Apply online with your proposal",
                      "Pitch to the selection panel"],
    },
    {
        "slug": "global-accelerator-call", "name": "Demo Global Accelerator Call",
        "org": "Demo Global Innovation Network (synthetic)", "scope": "international", "country": "International",
        "accepts_indian": True,
        "summary": "A virtual and in-person accelerator programme for registered startups with paying customers "
                   "that want to enter international markets.",
        "stages": ["business_growth", "global_expansion"], "sectors": [],
        "applicants": ["startup_founder", "entrepreneur"],
        "support": ["international_expansion", "mentorship", "market_access"], "categories": ["acceleration"],
        "funding_type": "non_financial", "max": None, "deadline_type": "rolling",
        "rules": [
            R("registered", "Startup is a registered legal entity", F("startup_registered", "is_true")),
            R("customers", "Startup has paying customers", F("has_customers", "is_true")),
            R("team", "Team has at least two members", F("team_size", "gte", 2)),
        ],
        "documents": ["pitch_deck", "incorporation_certificate"],
        "procedure": ["Submit an online application", "Video interview", "Cohort selection"],
    },
    {
        "slug": "innovation-prototype-grant", "name": "Demo Innovation Prototype Grant",
        "org": "Demo State Innovation Agency (synthetic)", "scope": "state",
        "states": ["Maharashtra", "Gujarat", "Karnataka"],
        "summary": "Prototype-stage grant for students and early-stage founders in eligible states.",
        "stages": ["prototype"], "sectors": [], "applicants": ["student", "startup_founder", "individual_innovator"],
        "support": ["prototype_funding"], "categories": ["grant"],
        "funding_type": "grant", "max": 1000000, "trl": (5, 7), "closes": 60, "opens": -10,
        "rules": [
            R("applicant", "Applicant is a student or early-stage founder",
              F("applicant_type", "in", ["student", "startup_founder", "individual_innovator"])),
            R("stage", "Innovation is at prototype stage", F("stage", "eq", "prototype")),
            R("state", "Based in an eligible state", F("state", "in", ["Maharashtra", "Gujarat", "Karnataka"])),
        ],
        "documents": ["mentor_endorsement", "project_proposal"],
        "procedure": ["Secure an endorsement letter from a mentor or incubator", "Submit the online form",
                      "Technical review"],
    },
    {
        "slug": "seed-support", "name": "Demo Seed Support Programme",
        "org": "Demo National Innovation Council (synthetic)", "scope": "national",
        "summary": "Seed funding for newly incorporated, DPIIT-recognised startups.",
        "stages": ["startup_formation"], "sectors": [], "applicants": ["startup_founder", "entrepreneur"],
        "support": ["seed_funding", "incubation"], "categories": ["seed_funding", "recognition"],
        "funding_type": "convertible", "max": 2000000, "closes": 75, "opens": -5,
        "rules": [
            R("applicant", "Applicant is a startup founder or entrepreneur",
              F("applicant_type", "in", ["startup_founder", "entrepreneur"])),
            R("registered", "Startup is a registered legal entity", F("startup_registered", "is_true")),
            R("dpiit", "Startup is recognised by DPIIT", F("dpiit_recognised", "is_true")),
            R("age", "Company incorporated not more than 2 years ago", F("company_age_years", "lte", 2)),
        ],
        "documents": ["incorporation_certificate", "dpiit_certificate", "business_plan", "pitch_deck"],
        "procedure": ["Apply through an approved incubator", "Incubator evaluation", "Disbursement"],
        # version 2 published later by the seed to demonstrate change detection/alerts
        "v2_applicants": ["startup_founder", "entrepreneur", "student"],
    },
    {
        "slug": "faculty-patent-facilitation", "name": "Demo Faculty Patent Facilitation Scheme",
        "org": "Demo IP Facilitation Cell (synthetic)", "scope": "national",
        "summary": "Covers patent search and filing support for inventions from academic labs.",
        "stages": ["poc", "prototype"], "sectors": [], "applicants": ["faculty", "researcher"],
        "support": ["patent_assistance"], "categories": ["ip_support"],
        "funding_type": "grant", "max": 300000, "deadline_type": "rolling",
        "rules": [
            R("applicant", "Applicant is a faculty member or researcher", F("applicant_type", "in", ["faculty", "researcher"])),
            R("affiliation", "Applicant is affiliated with an academic or research institution",
              F("has_institutional_affiliation", "is_true")),
            R("not_granted", "Invention is already granted a patent", F("patent_status", "eq", "granted"),
              kind="exclusion"),
        ],
        "documents": ["patent_documents", "institution_endorsement"],
        "procedure": ["Submit invention disclosure", "Prior-art search by the cell", "Filing support"],
    },
    {
        "slug": "research-commercialisation-grant", "name": "Demo Research Commercialisation Grant",
        "org": "Demo National Innovation Council (synthetic)", "scope": "national",
        "summary": "Supports faculty-led teams to translate lab research into products, licences or spin-outs.",
        "stages": ["prototype", "startup_formation"], "sectors": ["healthcare", "biotech", "deeptech", "ai_ml"],
        "applicants": ["faculty", "researcher"], "support": ["research_grant", "market_access"],
        "categories": ["research_funding", "tech_transfer"], "funding_type": "grant", "max": 5000000,
        "trl": (4, 7), "closes": 50, "opens": -15,
        "rules": [
            R("applicant", "Principal investigator is a faculty member or researcher",
              F("applicant_type", "in", ["faculty", "researcher"])),
            R("affiliation", "Applicant has an institutional affiliation", F("has_institutional_affiliation", "is_true")),
            R("trl", "Technology Readiness Level is 4 or higher", F("trl", "gte", 4)),
            R("sector", "Research is in health, biotech, deep tech or AI",
              F("sectors", "intersects", ["healthcare", "biotech", "deeptech", "ai_ml"])),
        ],
        "documents": ["project_proposal", "institution_endorsement", "budget_estimate"],
        "procedure": ["Submit a commercialisation plan", "Expert review", "Milestone-based funding"],
    },
    {
        "slug": "medtech-validation-facility", "name": "Demo MedTech Validation and Testing Facility",
        "org": "Demo National Innovation Council (synthetic)", "scope": "national",
        "summary": "Subsidised access to testing labs and clinical validation partners for medical devices.",
        "stages": ["prototype"], "sectors": ["healthcare", "biotech"], "applicants": [],
        "support": ["testing_facilities", "lab_access"], "categories": ["infrastructure"],
        "funding_type": "non_financial", "max": None, "deadline_type": "rolling",
        "rules": [
            R("sector", "Innovation is a healthcare or biotech product", F("sectors", "intersects", ["healthcare", "biotech"])),
        ],
        "documents": ["test_reports"],
        "procedure": ["Request a facility slot", "Technical feasibility check", "Testing"],
    },
    {
        "slug": "export-market-entry", "name": "Demo Export Market Entry Assistance",
        "org": "Demo Export Promotion Board (synthetic)", "scope": "national",
        "summary": "Partial reimbursement of market-entry costs for Indian ventures with an established domestic "
                   "customer base.",
        "stages": ["business_growth", "global_expansion"], "sectors": [],
        "applicants": ["startup_founder", "msme", "entrepreneur"],
        "support": ["international_expansion", "market_access"], "categories": ["export_promotion"],
        "funding_type": "grant", "max": 2500000, "closes": 35, "opens": -25,
        "rules": [
            R("registered", "Applicant is a registered legal entity", F("startup_registered", "is_true")),
            R("customers", "Applicant has paying customers in India", F("has_customers", "is_true")),
            R("revenue", "Annual revenue of at least ₹10 lakh (illustrative)", F("annual_revenue_inr", "gte", 1000000)),
        ],
        "documents": ["export_plan", "financial_statements", "incorporation_certificate"],
        "procedure": ["Submit an export plan", "Approval of eligible expenses", "Claim reimbursement"],
    },
    {
        "slug": "trade-fair-support", "name": "Demo International Trade Fair Participation Support",
        "org": "Demo Export Promotion Board (synthetic)", "scope": "national",
        "summary": "Support towards stall and travel costs at international trade fairs.",
        "stages": ["global_expansion"], "sectors": [], "applicants": ["msme", "startup_founder"],
        "support": ["international_expansion"], "categories": ["export_promotion", "market_access"],
        "funding_type": "grant", "max": 500000, "closes": 12, "opens": -40,
        "rules": [
            R("registered", "Applicant is a registered legal entity", F("startup_registered", "is_true")),
            R("recognition", "Applicant is DPIIT-recognised or an MSME",
              {"any": [F("dpiit_recognised", "is_true"), F("applicant_type", "eq", "msme")]}),
        ],
        "documents": ["incorporation_certificate", "export_plan"],
        "procedure": ["Choose an approved fair", "Apply at least 30 days before the fair", "Claim after participation"],
    },
    {
        "slug": "smart-villages-hackathon", "name": "Demo Smart Villages Hackathon",
        "org": "Demo National Innovation Council (synthetic)", "scope": "national",
        "summary": "A 48-hour hackathon for ideas that improve rural livelihoods, farming and sustainability.",
        "stages": ["idea"], "sectors": ["social_innovation", "agritech", "sustainability"],
        "applicants": ["student", "individual_innovator"], "support": ["mentorship"],
        "categories": ["challenge"], "funding_type": "prize", "max": 100000, "closes": 8, "opens": -14,
        "rules": [
            R("applicant", "Participants are students or individual innovators",
              F("applicant_type", "in", ["student", "individual_innovator"])),
            R("team", "Team of 2 to 6 members", F("team_size", "between", [2, 6])),
        ],
        "documents": ["project_proposal"],
        "procedure": ["Register your team", "Attend the hackathon", "Final pitch"],
    },
    {
        "slug": "university-pre-incubation", "name": "Demo University Pre-Incubation Programme",
        "org": "Demo University Incubation Centre (synthetic)", "scope": "state", "states": ["Maharashtra"],
        "summary": "Six-month pre-incubation with mentoring, workspace and lab access for campus innovators.",
        "stages": ["idea", "poc"], "sectors": [], "applicants": ["student", "faculty", "researcher"],
        "support": ["incubation", "mentorship", "lab_access"], "categories": ["pre_incubation", "mentorship"],
        "funding_type": "non_financial", "max": None, "deadline_type": "rolling",
        "rules": [
            R("affiliation", "Applicant is affiliated with a partner institution", F("has_institutional_affiliation", "is_true")),
            R("state", "Based in Maharashtra", F("state", "eq", "Maharashtra")),
        ],
        "documents": ["project_proposal"],
        "procedure": ["Submit an idea note", "Interview with the incubation team", "Join the cohort"],
    },
    {
        "slug": "poc-lab-access-grant", "name": "Demo Proof-of-Concept Lab Access Grant",
        "org": "Demo National Innovation Council (synthetic)", "scope": "national",
        "summary": "Funds laboratory time and materials to demonstrate deep-tech concepts.",
        "stages": ["poc"], "sectors": ["deeptech", "robotics", "ai_ml", "clean_energy"],
        "applicants": ["individual_innovator", "student", "researcher", "startup_founder"],
        "support": ["lab_access", "prototype_funding"], "categories": ["grant", "infrastructure"],
        "funding_type": "grant", "max": 700000, "trl": (2, 4), "opens": 20, "closes": 80,
        "rules": [
            R("stage", "Innovation is at proof-of-concept stage", F("stage", "eq", "poc")),
            R("sector", "Deep-tech, robotics, AI or clean-energy innovation",
              F("sectors", "intersects", ["deeptech", "robotics", "ai_ml", "clean_energy"])),
        ],
        "documents": ["project_proposal", "budget_estimate"],
        "procedure": ["Submit a technical note", "Lab matching", "Grant agreement"],
    },
    {
        "slug": "startup-recognition-facilitation", "name": "Demo Startup Recognition Facilitation Desk",
        "org": "Demo National Innovation Council (synthetic)", "scope": "national",
        "summary": "Free guidance to help newly registered ventures obtain startup recognition.",
        "stages": ["startup_formation"], "sectors": [], "applicants": ["startup_founder", "entrepreneur"],
        "support": ["mentorship"], "categories": ["recognition", "mentorship"],
        "funding_type": "non_financial", "max": None, "deadline_type": "rolling",
        "rules": [
            R("registered", "Venture is a registered legal entity", F("startup_registered", "is_true")),
            R("age", "Incorporated within the last 10 years", F("company_age_years", "lte", 10)),
        ],
        "documents": ["incorporation_certificate"],
        "procedure": ["Book a session", "Document review", "Guided application on the official recognition portal"],
    },
    {
        "slug": "growth-loan-msme", "name": "Demo Growth Loan for Innovative Enterprises",
        "org": "Demo Development Finance Bank (synthetic)", "scope": "national",
        "summary": "Working-capital and expansion loans for innovative enterprises with revenue.",
        "stages": ["business_growth"], "sectors": [], "applicants": ["msme", "startup_founder"],
        "support": ["business_loans"], "categories": ["loan"],
        "funding_type": "loan", "max": 10000000, "min": 1000000, "deadline_type": "rolling",
        "rules": [
            R("registered", "Borrower is a registered legal entity", F("startup_registered", "is_true")),
            R("revenue", "Annual revenue of at least ₹25 lakh (illustrative)", F("annual_revenue_inr", "gte", 2500000)),
        ],
        "documents": ["financial_statements", "business_plan", "incorporation_certificate"],
        "procedure": ["Online loan application", "Credit appraisal", "Sanction"],
    },
    {
        "slug": "climate-venture-equity", "name": "Demo Climate Venture Equity Fund",
        "org": "Demo Development Finance Bank (synthetic)", "scope": "national",
        "summary": "Equity investment in growth-stage climate, clean-energy and circular-economy startups.",
        "stages": ["business_growth"], "sectors": ["clean_energy", "sustainability", "waste_management"],
        "applicants": ["startup_founder"], "support": ["equity_investment"], "categories": ["equity"],
        "funding_type": "equity", "max": 20000000, "closes": 100, "opens": -10,
        "rules": [
            R("registered", "Startup is a registered legal entity", F("startup_registered", "is_true")),
            R("dpiit", "Startup is recognised by DPIIT", F("dpiit_recognised", "is_true")),
            R("sector", "Climate, clean energy or waste management venture",
              F("sectors", "intersects", ["clean_energy", "sustainability", "waste_management"])),
        ],
        "documents": ["pitch_deck", "financial_statements"],
        "procedure": ["Submit pitch deck", "Due diligence", "Investment committee"],
    },
    {
        "slug": "southern-state-startup-grant", "name": "Demo Southern States Startup Grant",
        "org": "Demo Southern States Startup Mission (synthetic)", "scope": "state", "states": ["Kerala", "Tamil Nadu"],
        "summary": "Seed grant for DPIIT-recognised startups based in the participating states.",
        "stages": ["startup_formation"], "sectors": [], "applicants": ["startup_founder"],
        "support": ["seed_funding"], "categories": ["seed_funding", "grant"],
        "funding_type": "grant", "max": 1200000, "closes": 45, "opens": -15,
        "rules": [
            R("state", "Startup is based in Kerala or Tamil Nadu", F("state", "in", ["Kerala", "Tamil Nadu"])),
            R("dpiit", "Startup is recognised by DPIIT", F("dpiit_recognised", "is_true")),
        ],
        "documents": ["dpiit_certificate", "pitch_deck"],
        "procedure": ["Online application", "Jury pitch", "Grant agreement"],
    },
    {
        "slug": "women-innovators-fellowship", "name": "Demo Women Innovators Fellowship",
        "org": "Demo National Innovation Council (synthetic)", "scope": "national",
        "summary": "Fellowship and mentoring reserved for women-led innovation teams.",
        "stages": ["idea", "poc", "prototype"], "sectors": [],
        "applicants": ["student", "researcher", "individual_innovator", "startup_founder", "faculty"],
        "support": ["mentorship", "prototype_funding"], "categories": ["fellowship", "mentorship"],
        "funding_type": "grant", "max": 400000, "closes": 55, "opens": -5,
        "rules": [R("women_led", "Innovation team is led by a woman", F("women_led", "is_true"))],
        "documents": ["project_proposal"],
        "procedure": ["Online application", "Interview", "Fellowship onboarding"],
    },
    {
        "slug": "expired-innovation-grant", "name": "Demo Expired Innovation Grant",
        "org": "Demo National Innovation Council (synthetic)", "scope": "national",
        "summary": "A past call kept to demonstrate how closed opportunities are handled.",
        "stages": ["prototype"], "sectors": [], "applicants": ["student", "startup_founder"],
        "support": ["prototype_funding"], "categories": ["grant"],
        "funding_type": "grant", "max": 300000, "closes": -20, "opens": -80,
        "rules": [R("applicant", "Applicant is a student or startup founder",
                    F("applicant_type", "in", ["student", "startup_founder"]))],
        "documents": ["project_proposal"],
        "procedure": ["Applications are closed"],
    },
    {
        "slug": "agritech-mentoring-network", "name": "Demo AgriTech Mentoring Network",
        "org": "Demo State Innovation Agency (synthetic)", "scope": "national",
        "summary": "Volunteer mentors from agriculture universities and industry. Next intake date not yet announced.",
        "stages": ["idea", "poc", "prototype"], "sectors": ["agritech"], "applicants": [],
        "support": ["mentorship"], "categories": ["mentorship"],
        "funding_type": "non_financial", "max": None, "deadline_type": "unknown",
        "rules": [R("sector", "Innovation is in agriculture or allied sectors", F("sectors", "intersects", ["agritech"]))],
        "documents": [],
        "procedure": ["Express interest", "Mentor matching"],
    },
    {
        "slug": "global-health-challenge", "name": "Demo Global Health Innovation Challenge",
        "org": "Demo Global Innovation Network (synthetic)", "scope": "international", "country": "International",
        "accepts_indian": True,
        "summary": "International challenge awarding prizes and pilot partnerships for low-cost health innovations.",
        "stages": ["poc", "prototype"], "sectors": ["healthcare"],
        "applicants": ["researcher", "faculty", "startup_founder"], "support": ["research_grant", "market_access"],
        "categories": ["challenge"], "funding_type": "prize", "max": 50000, "currency": "USD", "closes": 65,
        "opens": -10,
        "rules": [
            R("applicant", "Applicants are researchers, faculty or startup founders",
              F("applicant_type", "in", ["researcher", "faculty", "startup_founder"])),
            R("sector", "Innovation addresses a healthcare need", F("sectors", "intersects", ["healthcare"])),
        ],
        "documents": ["project_proposal", "budget_estimate"],
        "procedure": ["Submit a concept note", "Full proposal for shortlisted teams", "Final pitch"],
    },
]

# A draft with contradictory criteria – used to demonstrate conflict detection in the rule editor.
CONFLICTING_DRAFT = {
    "slug": "conflicting-criteria-draft", "name": "Demo Conflicting Criteria Draft",
    "org": "Demo National Innovation Council (synthetic)", "scope": "national",
    "summary": "Draft record with intentionally conflicting criteria (for reviewer training).",
    "stages": ["prototype"], "sectors": [], "applicants": ["student"], "support": ["prototype_funding"],
    "categories": ["grant"], "funding_type": "grant", "max": 100000, "closes": 30, "opens": -1,
    "rules": [
        R("applicant_student", "Applicant is a student", F("applicant_type", "in", ["student"])),
        R("applicant_faculty", "Applicant is a faculty member", F("applicant_type", "in", ["faculty"])),
    ],
    "documents": [], "procedure": [],
}

DEMO_INSTITUTION = ("Demo Institute of Technology (synthetic)", "university", "Maharashtra", "Pune")

PERSONAS = [
    {
        "email": "ananya.demo@startupconnect.example", "name": "Ananya (demo persona)",
        "profile": {"applicant_type": "student", "country": "India", "state": "Maharashtra", "district": "Pune",
                    "has_institutional_affiliation": True, "age": 21},
        "project": {"title": "Soil moisture monitoring system for small farmers",
                    "description": "Low-cost IoT sensors and a mobile app that tell small farmers when to irrigate.",
                    "problem_statement": "Small farmers over- or under-irrigate because soil moisture is hard to measure.",
                    "proposed_solution": "Solar-powered soil sensors with SMS alerts in local languages.",
                    "technology_used": "IoT sensors, LoRa, Android app",
                    "sectors": ["agritech"], "stage_code": "prototype", "trl": 5,
                    "support_needed": ["prototype_funding", "testing_facilities"],
                    "funding_requirement_inr": 300000, "team_size": 3,
                    "available_documents": ["project_proposal", "prototype_demo", "student_id"]},
    },
    {
        "email": "meera.demo@startupconnect.example", "name": "Dr. Meera (demo persona)",
        "profile": {"applicant_type": "faculty", "country": "India", "state": "Maharashtra", "district": "Pune",
                    "has_institutional_affiliation": True},
        "project": {"title": "Point-of-care anaemia screening device",
                    "description": "A non-invasive device developed in the lab to screen for anaemia in rural clinics.",
                    "sectors": ["healthcare"], "stage_code": "prototype", "trl": 4,
                    "support_needed": ["patent_assistance", "research_grant", "market_access"],
                    "patent_status": "idea", "funding_requirement_inr": 2500000, "team_size": 4,
                    "available_documents": ["project_proposal", "institution_endorsement"]},
    },
    {
        "email": "arjun.demo@startupconnect.example", "name": "Arjun (demo persona)",
        "profile": {"applicant_type": "startup_founder", "country": "India", "state": "Karnataka",
                    "district": "Bengaluru Urban", "has_institutional_affiliation": False},
        "project": {"title": "AI route optimisation for regional logistics",
                    "description": "SaaS platform used by Indian logistics firms; now exploring South-East Asia.",
                    "sectors": ["ai_ml", "cloud"], "stage_code": "business_growth", "trl": 9,
                    "support_needed": ["international_expansion", "market_access"],
                    "startup_registered": True, "dpiit_recognised": True, "incorporation_years_ago": 4,
                    "team_size": 18, "annual_revenue_inr": 12000000, "has_customers": True,
                    "exports_or_intl_customers": False, "funding_requirement_inr": 2000000,
                    "available_documents": ["incorporation_certificate", "dpiit_certificate", "financial_statements",
                                            "pitch_deck"]},
    },
]

STAFF = [
    ("admin@startupconnect.example", "Platform Administrator (demo)", "admin"),
    ("reviewer@startupconnect.example", "Scheme Reviewer (demo)", "reviewer"),
    ("incubation@startupconnect.example", "Incubation Centre Lead (demo)", "institution_admin"),
]

# Shared demo password, printed by the seed command. Change or disable for any real deployment.
DEMO_PASSWORD = "Demo@StartupConnect1"
