"""Controlled vocabularies: canonical term -> phrases that mean it.

Everything downstream (keyword extraction, fact extraction, rules) works on the
canonical names, so a call that says "start-up" and a profile that says
"startup" match. Extend these lists to cover your domain.
"""

APPLICANT_TYPES: dict[str, list[str]] = {
    "startup": ["startup", "start-up", "start up", "dpiit recognised", "dpiit recognized", "early stage venture"],
    "msme": ["msme", "msmes", "sme", "smes", "small and medium enterprise", "micro, small and medium",
             "micro small and medium", "small business", "small businesses"],
    "company": ["company", "companies", "private limited", "pvt ltd", "industry", "for-profit", "for profit"],
    "researcher": ["researcher", "researchers", "scientist", "scientists", "faculty", "principal investigator",
                   "investigators", "academic staff"],
    "student": ["student", "students", "phd scholar", "phd scholars", "doctoral", "postgraduate",
                "undergraduate", "research scholar", "research scholars"],
    "university": ["university", "universities", "higher education institution", "higher education institutions",
                   "academic institution", "academic institutions", "college", "colleges", "institutes of higher"],
    "ngo": ["ngo", "ngos", "non-profit", "nonprofit", "not-for-profit", "not for profit", "section 8",
            "charitable organisation", "charitable organization", "civil society"],
    "individual": ["individual", "individuals", "innovator", "innovators"],
    "government": ["state government", "local government", "government agency", "public body", "municipality"],
}

SECTORS: dict[str, list[str]] = {
    "ai": ["artificial intelligence", "machine learning", "deep learning", "ai", "ml", "computer vision",
           "data science", "neural network"],
    "healthcare": ["healthcare", "health care", "health", "medical", "medicine", "medtech", "clinical", "hospital"],
    "biotech": ["biotech", "biotechnology", "life sciences", "genomics", "bioinformatics"],
    "agriculture": ["agriculture", "agritech", "agri-tech", "farming", "farmers", "crop", "food processing"],
    "cleantech": ["clean energy", "renewable", "solar", "wind energy", "cleantech", "clean tech", "green hydrogen",
                  "electric vehicle", "electric vehicles", "ev", "energy storage"],
    "climate": ["climate", "sustainability", "sustainable", "environment", "environmental", "carbon"],
    "education": ["education", "edtech", "teaching", "learning outcomes", "skilling", "skill development"],
    "fintech": ["fintech", "financial technology", "payments", "banking"],
    "manufacturing": ["manufacturing", "industry 4.0", "robotics", "automation", "hardware"],
    "water": ["water", "sanitation", "wastewater"],
    "space": ["space", "satellite", "aerospace"],
    "defence": ["defence", "defense", "security"],
    "social": ["social impact", "social enterprise", "rural development", "livelihood", "poverty"],
    "smart_cities": ["smart city", "smart cities", "urban mobility", "transport"],
    "iot": ["iot", "internet of things", "embedded systems", "sensors"],
    "cybersecurity": ["cybersecurity", "cyber security", "information security"],
}

COUNTRIES: dict[str, list[str]] = {
    "india": ["india", "indian"],
    "usa": ["united states", "u.s.", "usa", "american"],
    "uk": ["united kingdom", "uk", "britain", "british"],
    "eu": ["european union", "eu member state", "eu member states", "horizon europe"],
    "germany": ["germany", "german"],
    "france": ["france", "french"],
    "canada": ["canada", "canadian"],
    "australia": ["australia", "australian"],
    "japan": ["japan", "japanese"],
    "singapore": ["singapore"],
    "global": ["all countries", "any country", "worldwide", "global", "international applicants",
               "open to all nationalities"],
}

# Indian states and union territories (regions within a country).
REGIONS: dict[str, list[str]] = {
    name.lower().replace(" ", "_"): [name.lower()] + extra
    for name, extra in [
        ("Andhra Pradesh", []), ("Arunachal Pradesh", []), ("Assam", []), ("Bihar", []),
        ("Chhattisgarh", []), ("Goa", []), ("Gujarat", []), ("Haryana", []), ("Himachal Pradesh", []),
        ("Jharkhand", []), ("Karnataka", ["bengaluru", "bangalore"]), ("Kerala", []),
        ("Madhya Pradesh", []), ("Maharashtra", ["mumbai", "pune"]), ("Manipur", []), ("Meghalaya", []),
        ("Mizoram", []), ("Nagaland", []), ("Odisha", []), ("Punjab", []), ("Rajasthan", []),
        ("Sikkim", []), ("Tamil Nadu", ["chennai"]), ("Telangana", ["hyderabad"]), ("Tripura", []),
        ("Uttar Pradesh", []), ("Uttarakhand", []), ("West Bengal", ["kolkata"]),
        ("Delhi", ["new delhi", "nct of delhi"]), ("Jammu and Kashmir", []), ("Ladakh", []),
        ("Puducherry", []), ("Chandigarh", []),
    ]
}

WOMEN_PHRASES = ["women", "woman", "female", "women-led", "woman-led", "women led", "women entrepreneurs",
                 "women scientists", "girls"]

# Words that carry no search meaning in a funding request.
STOPWORDS = set("""
a about above after again against all am an and any are as at be because been before being below between both
but by can could did do does doing down during each few for from further had has have having he her here hers
herself him himself his how i if in into is it its itself just let me more most my myself no nor not now of off
on once only or other our ours ourselves out over own same she should so some such than that the their theirs
them themselves then there these they this those through to too under until up very was we were what when where
which while who whom why will with would you your yours yourself yourselves also please want wants wanted need
needs looking look find finding search searching get getting give tell show know like hello hi okay ok yes
something anything kind sort lot lots really currently am m s t d ll re ve i'm we're it's there's
fund funds funding funded grant grants scheme schemes opportunity opportunities apply applying application
available support money financial
""".split())
