"""Reference data: roles, taxonomies, and *candidate* official sources.

IMPORTANT: The organisations and URLs below are candidate sources only. They
are stored with ``verification_status="unverified"`` and ``active=False``.
An administrator must confirm each organisation, its official URL, its terms
of use and robots.txt before activating automated collection. The candidate
scheme names are queued as *pending verification* requests with no amounts,
deadlines or criteria filled in, and cannot be published until a reviewer
enters an official URL and details from the official guidelines.
"""

ORGANISATIONS = [
    # name, short, org_type, level, state, homepage (to be verified)
    ("Startup India (DPIIT)", "Startup India", "central_govt", "national", None, "https://www.startupindia.gov.in"),
    ("Department for Promotion of Industry and Internal Trade", "DPIIT", "central_govt", "national", None,
     "https://dpiit.gov.in"),
    ("Department of Science and Technology", "DST", "central_govt", "national", None, "https://dst.gov.in"),
    ("National Initiative for Developing and Harnessing Innovations (NIDHI), DST", "NIDHI", "central_govt",
     "national", None, "https://nidhi.dst.gov.in"),
    ("Biotechnology Industry Research Assistance Council", "BIRAC", "central_govt", "national", None,
     "https://birac.nic.in"),
    ("Department of Biotechnology", "DBT", "central_govt", "national", None, "https://dbtindia.gov.in"),
    ("Ministry of Electronics and Information Technology", "MeitY", "central_govt", "national", None,
     "https://www.meity.gov.in"),
    ("Atal Innovation Mission", "AIM", "central_govt", "national", None, "https://aim.gov.in"),
    ("Ministry of Micro, Small and Medium Enterprises", "MSME", "central_govt", "national", None,
     "https://msme.gov.in"),
    ("Anusandhan National Research Foundation", "ANRF", "research_funder", "national", None, "https://anrf.res.in"),
    ("Technology Development Board", "TDB", "central_govt", "national", None, "https://tdb.gov.in"),
    ("Small Industries Development Bank of India", "SIDBI", "central_govt", "national", None, "https://www.sidbi.in"),
    ("Office of the Controller General of Patents, Designs and Trade Marks (IP India)", "IP India", "ip_support",
     "national", None, "https://ipindia.gov.in"),
    ("Directorate General of Foreign Trade", "DGFT", "export_promotion", "national", None, "https://www.dgft.gov.in"),
    ("Department of Commerce, Ministry of Commerce and Industry", "DoC", "export_promotion", "national", None,
     "https://commerce.gov.in"),
    ("Maharashtra State Innovation Society", "MSInS", "state_govt", "state", "Maharashtra", "https://msins.in"),
    ("Kerala Startup Mission", "KSUM", "state_govt", "state", "Kerala", "https://startupmission.kerala.gov.in"),
    ("Startup Karnataka", "Startup Karnataka", "state_govt", "state", "Karnataka", "https://startup.karnataka.gov.in"),
    ("StartupTN (Tamil Nadu Startup and Innovation Mission)", "StartupTN", "state_govt", "state", "Tamil Nadu",
     "https://startuptn.in"),
    ("Startup Gujarat", "Startup Gujarat", "state_govt", "state", "Gujarat", None),
    ("Telangana innovation ecosystem (T-Hub / TSIC)", "Telangana", "state_govt", "state", "Telangana", None),
    ("European Commission – Funding & Tenders", "EC", "international", "international", None,
     "https://ec.europa.eu/info/funding-tenders/opportunities/portal/"),
    ("Horizon Europe (European Commission)", "Horizon Europe", "international", "international", None,
     "https://research-and-innovation.ec.europa.eu"),
    ("United Nations Development Programme", "UNDP", "international", "international", None, "https://www.undp.org"),
    ("World Bank", "World Bank", "international", "international", None, "https://www.worldbank.org"),
    ("Asian Development Bank", "ADB", "international", "international", None, "https://www.adb.org"),
]

# Candidate scheme names to be researched and verified by reviewers.
CANDIDATE_SCHEMES = [
    ("Startup India Seed Fund Scheme (SISFS)", "Startup India (DPIIT)"),
    ("Fund of Funds for Startups (FFS)", "Department for Promotion of Industry and Internal Trade"),
    ("Credit Guarantee Scheme for Startups (CGSS)", "Department for Promotion of Industry and Internal Trade"),
    ("Scheme for Facilitating Start-ups Intellectual Property Protection (SIPP)",
     "Office of the Controller General of Patents, Designs and Trade Marks (IP India)"),
    ("NIDHI-PRAYAS", "National Initiative for Developing and Harnessing Innovations (NIDHI), DST"),
    ("NIDHI Entrepreneur-in-Residence (EIR)", "National Initiative for Developing and Harnessing Innovations (NIDHI), DST"),
    ("Biotechnology Ignition Grant (BIG)", "Biotechnology Industry Research Assistance Council"),
    ("Atal New India Challenge", "Atal Innovation Mission"),
    ("Technology Incubation and Development of Entrepreneurs (TIDE 2.0)",
     "Ministry of Electronics and Information Technology"),
    ("Market Access Initiative (MAI)", "Department of Commerce, Ministry of Commerce and Industry"),
    ("EIC Accelerator (Horizon Europe)", "Horizon Europe (European Commission)"),
]

SCHEME_CATEGORY_DESCRIPTIONS = {
    "grant": "Non-repayable financial assistance",
    "seed_funding": "Early-stage capital for newly formed ventures",
    "loan": "Repayable debt finance",
    "equity": "Investment in exchange for ownership",
    "challenge": "Competitions with prizes or pilots",
}
