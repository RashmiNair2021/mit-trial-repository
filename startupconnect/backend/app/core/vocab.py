"""Controlled vocabularies shared by onboarding, the rule engine and ingestion."""
from __future__ import annotations

APPLICANT_TYPES = {
    "student": "Student",
    "faculty": "Faculty member",
    "researcher": "Researcher",
    "individual_innovator": "Individual innovator",
    "entrepreneur": "Entrepreneur",
    "startup_founder": "Startup founder",
    "msme": "MSME",
    "other": "Other",
}

SECTORS = {
    "ai_ml": ("Artificial Intelligence and Machine Learning",
              ["ai", "artificial intelligence", "machine learning", "ml", "deep learning", "computer vision",
               "nlp", "neural", "detection", "prediction"]),
    "healthcare": ("Healthcare and MedTech", ["health", "healthcare", "healthtech", "medtech", "medical", "diagnostic",
                                              "hospital", "clinical", "patient", "medicine", "anaemia"]),
    "agritech": ("Agriculture and AgriTech", ["agri", "agriculture", "agritech", "farm", "farmer", "crop",
                                              "soil", "irrigation", "poultry", "livestock", "dairy",
                                              "fisheries", "food"]),
    "biotech": ("Biotechnology", ["biotech", "biotechnology", "bio", "genomics", "life sciences"]),
    "robotics": ("Robotics", ["robot", "robotics", "drone", "automation"]),
    "edtech": ("Education and EdTech", ["education", "edtech", "e-learning", "school", "teaching"]),
    "clean_energy": ("Clean Energy", ["clean energy", "solar", "renewable", "battery", "ev", "hydrogen"]),
    "sustainability": ("Sustainability", ["sustainability", "climate", "environment", "green", "water"]),
    "waste_management": ("Waste Management", ["waste", "recycling", "circular"]),
    "manufacturing": ("Manufacturing", ["manufacturing", "industry 4.0", "factory", "production"]),
    "automotive": ("Automotive", ["automotive", "vehicle", "mobility"]),
    "cybersecurity": ("Cybersecurity", ["cyber", "cybersecurity", "security", "privacy"]),
    "cloud": ("Cloud Computing", ["cloud", "saas", "devops"]),
    "deeptech": ("DeepTech", ["deeptech", "deep tech", "quantum", "semiconductor", "advanced materials"]),
    "spacetech": ("Space Technology", ["space", "satellite", "spacetech"]),
    "fintech": ("FinTech", ["fintech", "finance", "payments", "banking", "insurance"]),
    "social_innovation": ("Social Innovation", ["social", "rural", "inclusion", "livelihood", "women"]),
    "other": ("Other", []),
}

# Six lifecycle stages from PDF p.10 with an indicative TRL mapping.
STAGES = [
    {"code": "idea", "name": "Idea", "order": 1, "trl": (1, 2),
     "support": ["Hackathons", "Ideation challenges", "Pre-incubation"],
     "description": "You have an idea or concept and are exploring whether it can work."},
    {"code": "poc", "name": "Proof of Concept", "order": 2, "trl": (3, 4),
     "support": ["Proof-of-concept grants", "Mentoring", "Laboratory access"],
     "description": "You are demonstrating that the core technology works."},
    {"code": "prototype", "name": "Prototype", "order": 3, "trl": (5, 6),
     "support": ["Prototype grants", "Patent and IP support", "Testing facilities"],
     "description": "You have a working prototype that needs validation and protection."},
    {"code": "startup_formation", "name": "Startup Formation", "order": 4, "trl": (6, 7),
     "support": ["Incubation", "Seed funding", "Startup recognition"],
     "description": "You are forming or have recently formed a company."},
    {"code": "business_growth", "name": "Business Growth", "order": 5, "trl": (8, 9),
     "support": ["Accelerators", "Loans and equity", "Market access"],
     "description": "You have customers and are scaling the business."},
    {"code": "global_expansion", "name": "Global Expansion", "order": 6, "trl": (9, 9),
     "support": ["Export promotion", "Global accelerators", "Market-entry support"],
     "description": "You are entering international markets."},
]
STAGE_ORDER = {s["code"]: s["order"] for s in STAGES}
STAGE_NAMES = {s["code"]: s["name"] for s in STAGES}

SUPPORT_TYPES = {
    "research_grant": "Research grant",
    "prototype_funding": "Prototype funding",
    "seed_funding": "Seed funding",
    "patent_assistance": "Patent assistance",
    "incubation": "Incubation",
    "mentorship": "Mentorship",
    "testing_facilities": "Testing facilities",
    "lab_access": "Laboratory access",
    "business_loans": "Business loans",
    "equity_investment": "Equity investment",
    "market_access": "Market access",
    "international_expansion": "International expansion",
}

FUNDING_TYPES = {
    "grant": "Grant", "loan": "Loan", "equity": "Equity", "convertible": "Convertible / quasi-equity",
    "prize": "Prize / challenge award", "non_financial": "Non-financial support", "mixed": "Mixed",
}

CATEGORIES = {
    "grant": "Grant funding", "seed_funding": "Seed funding", "loan": "Loans and debt",
    "equity": "Equity investment", "challenge": "Hackathons and innovation challenges",
    "pre_incubation": "Pre-incubation", "incubation": "Incubation", "acceleration": "Acceleration",
    "mentorship": "Mentorship", "infrastructure": "Labs and testing infrastructure",
    "ip_support": "Patent and IP support", "recognition": "Startup recognition",
    "market_access": "Market access", "export_promotion": "Export promotion",
    "research_funding": "Research funding", "tech_transfer": "Technology transfer and commercialisation",
    "fellowship": "Fellowships",
}

GEO_SCOPES = ["national", "state", "international"]
APPLICATION_STATUSES = ["open", "upcoming", "closed", "rolling", "unknown"]
LIFECYCLE_STATUSES = ["draft", "pending_review", "published", "archived", "retired"]
VERIFICATION_STATUSES = ["unverified", "verified", "needs_reverification", "rejected"]
TRACKER_STATUSES = ["interested", "preparing_documents", "ready_to_apply", "applied", "under_review",
                    "selected", "rejected"]

INDIAN_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
    "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands", "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep",
    "Puducherry",
]

# Supporting documents users can declare they have (distinct from eligibility facts).
DOCUMENT_TYPES = {
    "project_proposal": "Project proposal / concept note",
    "pitch_deck": "Pitch deck",
    "institution_endorsement": "Endorsement letter from institution",
    "mentor_endorsement": "Endorsement letter from a mentor or incubator",
    "student_id": "Student identity card / enrolment proof",
    "faculty_id": "Faculty appointment letter",
    "incorporation_certificate": "Certificate of incorporation",
    "dpiit_certificate": "DPIIT recognition certificate",
    "financial_statements": "Financial statements",
    "business_plan": "Business plan",
    "prototype_demo": "Prototype demonstration video / photos",
    "patent_documents": "Patent search / filing documents",
    "budget_estimate": "Budget estimate",
    "export_plan": "Export / market-entry plan",
    "test_reports": "Test / validation reports",
}

# Facts the eligibility engine can reason about. Used for validation and to
# generate progressive-profiling questions when a fact is missing.
FACT_FIELDS: dict[str, dict] = {
    "applicant_type": {"label": "Applicant type", "type": "enum", "options": list(APPLICANT_TYPES),
                       "question": "Who is applying (student, faculty, founder ...)?"},
    "country": {"label": "Country", "type": "string", "question": "Which country are you based in?"},
    "state": {"label": "State", "type": "enum", "options": INDIAN_STATES,
              "question": "Which state are you based in?"},
    "age": {"label": "Age", "type": "int", "question": "What is your age (in years)?"},
    "has_institutional_affiliation": {"label": "Institutional affiliation", "type": "bool",
                                      "question": "Are you affiliated with a university, college or institute?"},
    "sectors": {"label": "Innovation sector", "type": "list", "options": list(SECTORS),
                "question": "Which sector does your innovation belong to?"},
    "stage": {"label": "Innovation stage", "type": "enum", "options": list(STAGE_ORDER),
              "question": "What stage is your innovation at?"},
    "trl": {"label": "Technology Readiness Level", "type": "int",
            "question": "What is your Technology Readiness Level (1-9)? Choose 'unknown' if unsure."},
    "startup_registered": {"label": "Registered legal entity", "type": "bool",
                           "question": "Is your startup registered as a legal entity (company/LLP)?"},
    "dpiit_recognised": {"label": "DPIIT recognition", "type": "bool",
                         "question": "Is your startup recognised by DPIIT?"},
    "company_age_years": {"label": "Company age (years)", "type": "float",
                          "question": "When was your company incorporated?", "derived_from": "incorporation_date"},
    "annual_revenue_inr": {"label": "Annual revenue (INR)", "type": "float",
                           "question": "What was your annual revenue in the last financial year (INR)?"},
    "previous_funding_inr": {"label": "Previous funding received (INR)", "type": "float",
                             "question": "How much funding have you received so far (INR)?"},
    "previous_govt_grant": {"label": "Previous government grant", "type": "bool",
                            "question": "Have you previously received a government grant for this project?"},
    "team_size": {"label": "Team size", "type": "int", "question": "How many people are in your team?"},
    "patent_status": {"label": "Patent status", "type": "enum", "options": ["none", "idea", "filed", "granted"],
                      "question": "What is the patent status of your innovation?"},
    "has_customers": {"label": "Has paying customers", "type": "bool",
                      "question": "Does your venture have paying customers?"},
    "exports_or_intl_customers": {"label": "International customers / exports", "type": "bool",
                                  "question": "Do you already export or have international customers?"},
    "funding_requirement_inr": {"label": "Funding requirement (INR)", "type": "float",
                                "question": "How much funding do you need (INR)?"},
    "institution_endorsement": {"label": "Institution endorsement available", "type": "bool",
                                "question": "Can your institution provide an endorsement letter?"},
    "mentor_endorsement": {"label": "Mentor/incubator endorsement available", "type": "bool",
                           "question": "Can a mentor or incubator provide an endorsement letter?"},
    "women_led": {"label": "Women-led venture", "type": "bool",
                  "question": "Is your venture led by a woman founder? (only asked when a scheme reserves support)"},
}
