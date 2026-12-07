"""
SOLUCIR dashboard - data preparation.

Reads the SOLUCIR thesis database (Excel) and codes every case against the
conceptual scheme:

    System configuration  : Centralised / Decentralised
    a  Water sources      : Urban wastewater, Industrial wastewater, Stormwater runoff, Seawater
    b  Treatment barriers : Engineered (grey), Nature-based, Combined treatment trains
    c  Digital support    : Operation, Monitoring, Management
    d  Applications       : Urban, Agricultural, Industrial, Recreational, Environmental, Potable
    Cross-cutting         : Costs, Emissions, Legislation, Social acceptance

All coding rules are keyword rules on the extracted text fields and are listed
in README.md. Multi-label fields (a, c, d) are stored as Python lists.
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).parent / "data"
DEFAULT_FILE = DATA_DIR / "SOLUCIR_Thesis_Database_v46_TRL.xlsx"   # built by trl_classify.py from the v46 database

# ----------------------------------------------------------------------------
# Scheme definition (single source of truth for the app)
# ----------------------------------------------------------------------------
SCHEME = {
    "config": {"label": "System configuration", "items": ["Centralised", "Decentralised"]},
    "strand": {"label": "Decentralised system strand", "items": ["Water reuse", "Wastewater treatment", "Drinking water supply"]},
    "source": {"label": "Water sources", "letter": "a",
               "items": ["Urban wastewater", "Industrial wastewater", "Stormwater runoff", "Groundwater / springs",
                         "Surface water", "Seawater"]},
    "treatment": {"label": "Treatment barriers", "letter": "b",
                  "items": ["Engineered (grey) solutions", "Nature-based solutions", "Combined treatment trains"]},
    "digital": {"label": "Digital support", "letter": "c",
                "items": ["Operation", "Monitoring", "Management"]},
    "application": {"label": "Applications / end uses", "letter": "d",
                    "items": ["Urban uses", "Agricultural uses", "Industrial uses", "Recreational uses",
                              "Environmental uses", "Potable uses"]},
    "crosscut": {"label": "Cross-cutting assessment and implementation factors",
                 "items": ["Costs", "Emissions", "Legislation", "Social acceptance"]},
}
DIGITAL_SUB = {"Operation": "Process control", "Monitoring": "Quality verification", "Management": "Decision support"}

# Dimensions that can be used in heatmaps / Q&A (column name, label, multi-label?)
DIMENSIONS = {
    "strand": ("Strand (reuse / wastewater / drinking water)", False),
    "system_type": ("Decentralised system type", True),
    "config": ("System configuration", False),
    "source": ("Water source (a)", True),
    "source_detail": ("Water type (detailed)", True),
    "treatment": ("Treatment barrier (b)", False),
    "families": ("Technology family", True),
    "digital": ("Digital support (c)", True),
    "application": ("Reuse application (d)", True),
    "crosscut": ("Cross-cutting factor reported", True),
    "scale": ("Implementation scale", False),
    "status": ("Operational status", False),
    "trl_class": ("TRL class", False),
    "region": ("Region", False),
    "study_type": ("Study type", False),
    "gaps": ("Research gap theme", True),
}

# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
NR = re.compile(r"^\s*(not reported|not applicable|no report|not known|not assessed|n/?a|none|nan|-|\?)?\s*(\(|$)", re.I)


def s(x):
    return "" if x is None or (isinstance(x, float) and np.isnan(x)) else str(x)


def reported(x):
    """True when a field holds real content (not 'Not reported', 'Not applicable', ...)."""
    t = s(x).strip()
    return bool(t) and not NR.match(t)


def any_of(text, pattern):
    return re.search(pattern, text, re.I) is not None


# ----------------------------------------------------------------------------
# coding rules
# ----------------------------------------------------------------------------
def code_config(scale, text):
    sc = scale.lower()
    if re.match(r"\s*(household|building|neighbourhood|village|house|dwelling|private)", sc):
        return "Decentralised"
    if re.match(r"\s*(regional|national|state|metropolitan|municipal|city)", sc):
        return "Centralised"
    if any_of(text, r"de-?centrali[sz]|on-?site|onsite|satellite|small[- ]scale|cluster|household|off-grid"):
        return "Decentralised"
    if any_of(text, r"centrali[sz]ed|municipal (wwtp|wastewater treatment plant)|\bWWTPs?\b|\bWWTW\b|water reclamation plant|\bWRPs?\b|reclamation facility"):
        return "Centralised"
    if sc.startswith("industrial"):
        return "Decentralised"
    return "Not determined"


SOURCE_RULES = [
    ("Urban wastewater", r"municipal|domestic|sewage|grey ?water|gray ?water|black ?water|brown ?water|yellow ?water|urine|household|urban wastewater|wastewater effluent|secondary effluent|treated (waste)?water|septage|cesspit|faecal|fecal"),
    ("Industrial wastewater", r"industr|brewer|textile|dairy|food|cooling|blowdown|process water|mining|olive|winer|refiner|semiconductor|tannery|pulp|paper|pharma|slaughter|power plant|produced water"),
    ("Stormwater runoff", r"storm|rain|runoff|run-off"),
    ("Groundwater / springs", r"groundwater|ground water|aquifer|well|borehole|spring"),
    ("Surface water", r"surface water|river|lake|reservoir|stream"),
    ("Seawater", r"sea ?water|brackish|saline|desalin|ocean"),
]
SOURCE_DETAIL = [
    ("Municipal wastewater", r"municipal|sewage|urban wastewater|secondary effluent|wastewater effluent|treated (waste)?water|domestic wastewater"),
    ("Greywater", r"grey ?water|gray ?water"),
    ("Blackwater / source-separated", r"black ?water|brown ?water|yellow ?water|urine|faecal|fecal|cesspit|septage"),
    ("Industrial wastewater", SOURCE_RULES[1][1]),
    ("Rainwater / stormwater", SOURCE_RULES[2][1]),
    ("Groundwater / springs", SOURCE_RULES[3][1]),
    ("Surface water", SOURCE_RULES[4][1]),
    ("Seawater / brackish", SOURCE_RULES[5][1]),
]

# Decentralised system types (harmonised typology across the three literature strands)
SYSTEM_TYPES = [
    ("Rainwater harvesting", r"rain ?water|roof (run-?off|catchment|harvest)|\bRWH\b|cistern"),
    ("Greywater reuse", r"grey ?water|gray ?water"),
    ("Blackwater / source separation", r"black ?water|brown ?water|yellow ?water|urine|faec|fec(al|es)|source[- ]separat|dry toilet|composting toilet|vacuum toilet"),
    ("On-site / small domestic wastewater treatment", r"septic|on-?site|individual (treatment|system|wastewater)|small (wastewater|treatment|WWTP)|package plant|domestic wastewater|cesspool|<\s*2,?000 ?PE|rural (sanitation|wastewater)|village"),
    ("Municipal effluent reuse", r"municipal|secondary effluent|treated effluent|reclaimed|wastewater effluent|urban wastewater|sewage"),
    ("Industrial / agro-food wastewater", SOURCE_RULES[1][1]),
    ("Stormwater management", r"storm ?water|urban run-?off|SUDS|bioretention|rain garden"),
    ("Private wells / springs", r"private (well|borehole|water suppl)|household well|domestic well|\bsprings?\b|dug well|tube ?well|borehole|self-?suppl"),
    ("Small community water supplies", r"small (community|water suppl|drinking|system|supplies)|community water|rural water suppl|village water|small-scale suppl|water kiosk|piped scheme"),
    ("Small-scale desalination", r"desalin|brackish|sea ?water"),
]


STRAND_RULES = [("Drinking water supply", r"drinking"), ("Wastewater treatment", r"^full-text extraction")]


def code_strand(source):
    """literature strand of a study, from the 'Source' column of the Study index"""
    t = s(source).lower()
    for lab, rx in STRAND_RULES:
        if re.search(rx, t):
            return lab
    return "Water reuse"


NARROW_TYPES = {"Municipal effluent reuse", "Industrial / agro-food wastewater"}   # matched on water type + title only


def code_system_types(text, strand, narrow=""):
    out = []
    for lab, rx in SYSTEM_TYPES:
        if lab in NARROW_TYPES:
            if not re.search(rx, narrow, re.I):
                continue
        if lab == "Municipal effluent reuse" and strand == "Drinking water supply":
            continue
        if lab in ("Private wells / springs", "Small community water supplies") and strand != "Drinking water supply" \
                and not re.search(r"groundwater|drinking|potable", text, re.I):
            continue
        if lab in NARROW_TYPES or re.search(rx, text, re.I):
            out.append(lab)
    return out or ["Other / not specified"]


def code_multi(text, rules, empty):
    out = [lab for lab, rx in rules if any_of(text, rx)]
    return out or [empty]


DIGITAL_RULES = [
    ("Operation", r"\bPLC\b|SCADA|automat|control(ler|led| system)?|valve|setpoint|set-point|actuat|IoT|remote operation|timer|float switch|dosing control"),
    ("Monitoring", r"sensor|on-?line|monitor|probe|turbidity|conductivity|data ?logg|telemetr|real-time|flow ?meter|analy[sz]er|smart meter"),
    ("Management", r"decision[- ]support|\bDSS\b|digital twin|model|optimi[sz]|\bGIS\b|dashboard|planning tool|machine learning|artificial intelligence|\bAI\b|software|tool|simulat|forecast"),
]

APP_RULES = [
    ("Urban uses", r"toilet|flush|urban|landscap|garden|lawn|street|car wash|laundry|washing machine|non-?potable|cleaning|fire|hand ?wash|park|green (space|area)|municipal (use|irrigation)|building|domestic reuse|household reuse|ornamental|dust"),
    ("Agricultural uses", r"agricult|crop|farm|livestock|aquacultur|orchard|vegetable|forage|horticult|(?<!landscape )(?<!garden )irrigation|fertili[sz]"),
    ("Industrial uses", r"industr|cooling|boiler|process water|manufactur|semiconductor|mining|power plant|make-?up"),
    ("Recreational uses", r"recreation|golf|swimming|snow|leisure|amenity|fountain|recreational lake"),
    ("Environmental uses", r"environment|aquifer recharge|groundwater recharge|\bMAR\b|wetland|river|stream|ecolog|habitat|(stream|river|flow) augment|base ?flow|seawater barrier|environmental flow"),
    ("Potable uses", r"(?<!non-)(?<!non )potable|\bDPR\b|\bIPR\b|drinking[- ]water (supply|production|augmentation)"),
]

GAP_RULES = [
    ("Long-term / full-scale data", r"long[- ]term|short (operation|period|monitor|duration|campaign)|single (season|campaign)|few (months|samples)|limited (duration|period|operation)|full[- ]scale (data|validation|operation)|scale[- ]up|upscal|lab[- ]scale only|pilot only"),
    ("Cost and economic data", r"cost|capex|opex|economic|financ|price|tariff|affordab|business model"),
    ("Monitoring and sensors", r"monitor|sensor|sampling|on-?line|surrogate|verification|real-time"),
    ("Emerging contaminants and pathogens", r"emerging|micropollut|pharmac|pfas|antibiotic|\bARGs?\b|microplastic|pathogen|virus|helminth|microbial risk|qmra"),
    ("Energy, GHG and LCA", r"energy|ghg|greenhouse|carbon|emission|life[- ]cycle|\bLCA\b|footprint"),
    ("Regulation and standards", r"regulat|legislat|standard|guideline|permit|policy|governance|law"),
    ("Social acceptance and users", r"social|accept|perception|public|user|stakeholder|community|behaviour|behavior|willingness"),
    ("Operation, maintenance and skills", r"maintenan|operator|o&m|fouling|clogging|reliabil|failure|robust|training|skill|capacity building"),
    ("Data reporting and transferability", r"not reported|lack of data|data gap|missing data|incomplete|site[- ]specific|transferab|generali[sz]|comparab|heterogene|no (quantitative )?data|qualitative only|assumption"),
]

COUNTRY_ISO = {
    "algeria": "DZA", "australia": "AUS", "belgium": "BEL", "brazil": "BRA", "bulgaria": "BGR", "canada": "CAN",
    "chile": "CHL", "china": "CHN", "hong kong": "HKG", "cyprus": "CYP", "czech republic": "CZE", "czechia": "CZE",
    "denmark": "DNK", "egypt": "EGY", "ethiopia": "ETH", "france": "FRA", "germany": "DEU", "greece": "GRC",
    "india": "IND", "indonesia": "IDN", "iran": "IRN", "ireland": "IRL", "israel": "ISR", "italy": "ITA",
    "japan": "JPN", "jordan": "JOR", "lebanon": "LBN", "luxembourg": "LUX", "malaysia": "MYS", "mexico": "MEX",
    "morocco": "MAR", "namibia": "NAM", "netherlands": "NLD", "nigeria": "NGA", "norway": "NOR", "poland": "POL",
    "portugal": "PRT", "saudi arabia": "SAU", "serbia": "SRB", "singapore": "SGP", "south africa": "ZAF",
    "south korea": "KOR", "korea": "KOR", "spain": "ESP", "switzerland": "CHE", "taiwan": "TWN", "thailand": "THA",
    "turkiye": "TUR", "türkiye": "TUR", "turkey": "TUR", "aruba": "ABW", "grenada": "GRD", "usa": "USA", "united states": "USA", "uganda": "UGA",
    "united arab emirates": "ARE", "uae": "ARE", "united kingdom": "GBR", "uk": "GBR", "oman": "OMN",
    "united states virgin islands": "VIR", "peru": "PER", "kenya": "KEN", "tunisia": "TUN", "sweden": "SWE",
    "austria": "AUT", "finland": "FIN", "qatar": "QAT", "kuwait": "KWT", "pakistan": "PAK", "bangladesh": "BGD",
    "vietnam": "VNM", "philippines": "PHL", "new zealand": "NZL", "argentina": "ARG", "colombia": "COL",
    "slovakia": "SVK", "slovenia": "SVN", "romania": "ROU", "hungary": "HUN", "croatia": "HRV", "estonia": "EST",
    "latvia": "LVA", "lithuania": "LTU", "ukraine": "UKR", "moldova": "MDA", "montenegro": "MNE", "albania": "ALB",
    "bosnia and herzegovina": "BIH", "north macedonia": "MKD", "kosovo": "XKX", "iceland": "ISL", "malta": "MLT",
    "england": "GBR", "scotland": "GBR", "wales": "GBR", "northern ireland": "GBR", "great britain": "GBR",
    "ghana": "GHA", "nepal": "NPL", "sri lanka": "LKA", "cambodia": "KHM", "tanzania": "TZA", "zambia": "ZMB",
    "zimbabwe": "ZWE", "malawi": "MWI", "mozambique": "MOZ", "rwanda": "RWA", "senegal": "SEN", "burkina faso": "BFA",
    "mali": "MLI", "niger": "NER", "cameroon": "CMR", "botswana": "BWA", "madagascar": "MDG", "sudan": "SDN",
    "somalia": "SOM", "libya": "LBY", "yemen": "YEM", "iraq": "IRQ", "syria": "SYR", "bahrain": "BHR",
    "palestine": "PSE", "afghanistan": "AFG", "myanmar": "MMR", "laos": "LAO", "mongolia": "MNG", "fiji": "FJI",
    "ecuador": "ECU", "bolivia": "BOL", "venezuela": "VEN", "uruguay": "URY", "paraguay": "PRY", "guatemala": "GTM",
    "honduras": "HND", "haiti": "HTI", "cuba": "CUB", "jamaica": "JAM", "dominican republic": "DOM", "puerto rico": "PRI",
    "cape verde": "CPV", "cabo verde": "CPV", "maldives": "MDV", "canary islands": "ESP", "russia": "RUS",
    "kazakhstan": "KAZ", "uzbekistan": "UZB", "georgia": "GEO", "armenia": "ARM", "azerbaijan": "AZE", "belarus": "BLR",
    "the netherlands": "NLD", "holland": "NLD", "republic of korea": "KOR", "people's republic of china": "CHN",
}
ISO_NAME = {"XKX": "Kosovo", "USA": "United States", "GBR": "United Kingdom", "KOR": "South Korea", "ARE": "United Arab Emirates",
            "CZE": "Czech Republic", "TUR": "Türkiye", "HKG": "Hong Kong (China)", "VIR": "US Virgin Islands"}
REGION = {
    "Europe": "BEL BGR CYP CZE DNK FRA DEU GRC IRL ITA LUX NLD NOR POL PRT SRB ESP CHE GBR SWE AUT FIN SVK SVN ROU HUN HRV "
              "EST LVA LTU UKR MDA MNE ALB BIH MKD XKX ISL MLT RUS BLR",
    "North America": "USA CAN MEX VIR",
    "Latin America": "ABW GRD BRA CHL PER ARG COL ECU BOL VEN URY PRY GTM HND HTI CUB JAM DOM PRI",
    "Middle East & North Africa": "DZA EGY IRN ISR JOR LBN MAR SAU ARE OMN TUN QAT KWT TUR LBY YEM IRQ SYR BHR PSE",
    "Sub-Saharan Africa": "ETH NAM NGA ZAF UGA KEN GHA TZA ZMB ZWE MWI MOZ RWA SEN BFA MLI NER CMR BWA MDG SDN SOM CPV",
    "Asia": "CHN HKG IND IDN JPN MYS SGP KOR TWN THA PAK BGD VNM PHL NPL LKA KHM AFG MMR LAO MNG MDV KAZ UZB GEO ARM AZE",
    "Oceania": "AUS NZL FJI",
}
ISO_REGION = {iso: reg for reg, isos in REGION.items() for iso in isos.split()}


def code_country(c):
    """Return (list of ISO3 codes, label). Global / multi-country reviews -> []."""
    t = s(c)
    if re.match(r"\s*(global|not |no report|multiple|multi-country|generic|latin america|asean|european union)", t, re.I):
        return [], "Multi-country / global"
    head = re.split(r"[(]", t)[0]
    parts = [p.strip().lower() for p in re.split(r"[;/,]", head) if p.strip()]
    isos = []
    for p in parts:
        p = re.sub(r"\s+", " ", p)
        if p in COUNTRY_ISO:
            isos.append(COUNTRY_ISO[p])
        elif "hong kong" in t.lower():
            isos.append("HKG")
    isos = list(dict.fromkeys(isos))
    if not isos:
        return [], "Multi-country / global"
    return isos, "; ".join(ISO_NAME.get(i, parts[k].title() if k < len(parts) else i) for k, i in enumerate(isos))


SCALE_MAP = [("Household", r"^household"), ("Building", r"^building"), ("Neighbourhood / cluster", r"^neighbourhood"),
             ("Community / district", r"^(community|village)"), ("Industrial / commercial site", r"^industrial"),
             ("Pilot", r"^pilot"), ("Regional / national", r"^(regional|national|state|metropolitan|municipal|city)")]


def code_scale(x):
    t = s(x).strip().lower()
    for lab, rx in SCALE_MAP:
        if re.match(rx, t):
            return lab
    return "Not reported / n.a."


def code_status(x):
    t = s(x).lower()
    for lab, rx in [("Operational", r"^operational"), ("Pilot / demonstration", r"^pilot"), ("Under construction", r"construction"),
                    ("Planned", r"^planned"), ("Decommissioned", r"decommission")]:
        if re.search(rx, t):
            return lab
    return "Not reported / n.a."


def parse_removal(x):
    """Removal (%) as float; ranges -> mean; log removals ignored (not %)."""
    t = s(x)
    if not t or "log" in t.lower() or not re.search(r"\d", t) or NR.match(t):
        return np.nan
    nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", t.replace(",", "."))]
    nums = [n for n in nums if -100 <= n <= 100]
    if not nums:
        return np.nan
    if re.search(r"\d\s*[-–]\s*\d", t) and len(nums) >= 2:
        return float(np.mean(nums[:2]))
    return nums[0]



PEOPLE_UNIT = r"(PE|p\.?e\.?|inhabitants?|residents?|people|persons?|capita|school members|students|users|(?:building |daily )?occupants)"


def parse_people(x):
    """People served / population equivalent as a number, or NaN.

    Takes the first number that carries a person unit ('2,000 PE', '10 persons', '223 inhabitants',
    '6,193 people'), or a bare number ('2500').  Texts that start 'Not reported (...)' or 'Not applicable' and
    national / utility-wide figures are ignored: their numbers describe a wider catchment, not the plant."""
    t = s(x).strip()
    if not t or re.match(r"(not applicable|no report|not known|not assessed)", t, re.I):
        return np.nan
    if re.match(r"not reported(?! as pe)", t, re.I) or re.search(r"national", t, re.I):
        return np.nan
    t = re.sub(r"^not reported as pe\s*[;–-]?\s*", "", t, flags=re.I)
    if re.fullmatch(r"\s*~?\d[\d,]*(\.\d+)?\s*", t):
        return float(t.replace("~", "").replace(",", ""))
    for m in re.finditer(r"(?<![\w.])~?(\d[\d,]*(?:\.\d+)?)\s*(million\s+)?" + PEOPLE_UNIT + r"\b", t, re.I):
        num = float(m.group(1).replace(",", ""))
        return num * 1e6 if m.group(2) else num
    return np.nan


PAR_CAT = {"Emerging contaminats": "Emerging contaminants", "Microbiological": "Micro parameters",
           "Hydrogeological and environmental parameters": "Hydrogeological / environmental"}


# ----------------------------------------------------------------------------
# main loader
# ----------------------------------------------------------------------------
def load(path=DEFAULT_FILE):
    path = Path(path)
    lit = pd.read_excel(path, sheet_name="Literature dataset", header=1)
    lit = lit[lit["Case ID"].notna()].copy()
    trl = pd.read_excel(path, sheet_name="TRL classification", header=3)
    trl = trl[["Case ID", "TRL (standardised)", "TRL source", "Confidence", "Technology category", "Technology families",
               "Consistency check"]]
    lit = lit.drop(columns=[c for c in ["TRL (standardised)", "Maturity class", "TRL source", "Technology category"] if c in lit])
    df = lit.merge(trl, on="Case ID", how="left")
    si = pd.read_excel(path, sheet_name="Study index", header=10)
    si = si[si["Study ID"].astype(str).str.match(r"S\d+$")]
    strand_of = dict(zip(si["Study ID"].astype(str), si["Source"].map(code_strand)))

    out = pd.DataFrame({
        "study_id": df["Study ID"].astype(str),
        "case_id": df["Case ID"].astype(str),
        "authors": df["Authors"].map(s),
        "year": pd.to_numeric(df["Year"], errors="coerce"),
        "title": df["Title"].map(s),
        "doi": df["DOI or URL"].map(s),
        "study_type": df["Study type"].map(lambda x: "Other" if s(x).startswith("Other") else s(x)),
        "city": df["City"].map(s),
        "country_raw": df["Country"].map(s),
        "description": df["Case description"].map(s),
        "water_type": df["Type of water treated"].map(s),
        "treatment_train": df["Treatment train"].map(s),
        "scale_raw": df["Implementation scale"].map(s),
        "status_raw": df["Operational status"].map(s),
        "trl": pd.to_numeric(df["TRL (standardised)"], errors="coerce"),
        "trl_source": df["TRL source"].map(s),
        "trl_confidence": df["Confidence"].map(s),
        "trl_check": df["Consistency check"].map(s),
        "treatment_raw": df["Technology category"].map(s),
        "families": df["Technology families"].map(lambda x: [f for f in s(x).split("; ") if f and f != "Not specified"] or ["Not specified"]),
        "limitations": df["Study limitations"].map(s),
        "lessons": df["Lessons learned"].map(s),
        "digital_raw": df["Digital monitoring and control"].map(s),
        "use_raw": df["Use of recovered resources"].map(s),
        "standard_raw": df["Standard and application"].map(s),
        "capex": df["CAPEX (EUR)"].map(s), "opex": df["OPEX (value, unit)"].map(s),
    })

    # literature strand and decentralised system type
    out["strand"] = out["study_id"].map(strand_of).fillna("Water reuse")
    stxt = (df["Type of water treated"].map(s) + " | " + df["Title"].map(s) + " | " + df["Case description"].map(s) + " | " +
            df["Collection and storage systems"].map(s) + " | " + df["Implementation scale"].map(s))
    ntxt = df["Type of water treated"].map(s) + " | " + df["Title"].map(s)
    out["system_type"] = [code_system_types(t, st, n) for t, st, n in zip(stxt, out["strand"], ntxt)]

    # configuration
    txt = (df["Title"].map(s) + " " + df["Case description"].map(s) + " " + df["Implementation scale"].map(s))
    out["config"] = [code_config(s(sc), t) for sc, t in zip(df["Implementation scale"], txt)]
    out["scale"] = df["Implementation scale"].map(code_scale)
    out["status"] = df["Operational status"].map(code_status)

    # a - water sources
    wt = df["Type of water treated"].map(s) + " " + np.where(out["strand"] == "Drinking water supply",
                                                              df["Collection and storage systems"].map(s), "")
    out["source"] = [code_multi(t, SOURCE_RULES, "Not reported") for t in wt]
    out["source_detail"] = [code_multi(t, SOURCE_DETAIL, "Not reported") for t in wt]

    # b - treatment barrier
    tmap = {"Engineered (grey)": "Engineered (grey) solutions", "Nature-based (NBS)": "Nature-based solutions",
            "Combined (grey + NBS)": "Combined treatment trains"}
    out["treatment"] = out["treatment_raw"].map(lambda x: tmap.get(x, "Not specified"))

    # c - digital support
    out["digital"] = [code_multi(t, DIGITAL_RULES, "None reported") if reported(t) else ["None reported"]
                      for t in out["digital_raw"]]

    # d - applications
    apptxt = (df["Use of recovered resources"].map(s) + " | " + df["Standard and application"].map(s) + " | " +
              df["Primary users"].map(s))
    out["application"] = [code_multi(t, APP_RULES, "Not reported") for t in apptxt]
    out["application"] = [(["Potable uses"] if a == ["Not reported"] and st == "Drinking water supply" else a)
                          for a, st in zip(out["application"], out["strand"])]

    # cross-cutting factors (reported = the case gives information on it)
    def rep(*cols):
        return [any(reported(df[c].iloc[i]) for c in cols if c in df) for i in range(len(df))]
    cc = {
        "Costs": rep("CAPEX (EUR)", "OPEX (value, unit)", "Revenues (EUR/year)", "Avoided costs (EUR/year)", "Economic data notes"),
        "Emissions": rep("Direct GHG emissions (kg/year)", "GHG reduction vs baseline (tCO2e/year)", "Electricity use (value, unit, period)"),
        "Legislation": rep("Regulatory environment (1-4)", "Barriers and regulatory notes", "Compliance with standards"),
        "Social acceptance": rep("Public awareness (1-5)", "Public involvement (1-3)", "Community engagement and response"),
    }
    for k, v in cc.items():
        out["cc_" + k] = v
    out["crosscut"] = [[k for k in cc if out.at[i, "cc_" + k]] or ["None reported"] for i in out.index]

    # other assessed dimensions used in the evidence-gap map
    out["has_performance"] = rep("Removal efficiencies (%)", "Effluent quality (mg/L)")
    out["has_monitoring"] = [d != ["None reported"] for d in out["digital"]]
    out["has_risk"] = rep("Risk assessment", "Risk categories covered")
    out["has_operation"] = rep("Operational problems and solutions", "Reliability", "Redundancy, safeguards and failures")
    out["has_recovery"] = [any_of(s(a) + " " + s(b), r"nutrient|nitrogen|phosph|struvite|energy|biogas|heat|sludge|compost|biomass|metal|salt|fertili|biosolid|methane|hydrogen")
                           for a, b in zip(df["Recovered resources"], df["Energy recovered"].map(lambda x: x if reported(x) else ""))]

    # research-gap themes (limitations + lessons learned)
    gtxt = out["limitations"] + " | " + out["lessons"]
    out["gaps"] = [code_multi(t, GAP_RULES, "No gap stated") if reported(t.replace("|", "").strip()) else ["No gap stated"]
                   for t in gtxt]

    # TRL class
    out["trl_class"] = out["trl"].map(lambda t: "Not applicable" if np.isnan(t) else
                                      "Research (TRL 1-3)" if t <= 3 else "Development (TRL 4-6)" if t <= 6 else "Deployment (TRL 7-9)")

    # geography
    cc_ = df["Country"].map(code_country)
    out["iso"] = [c[0] for c in cc_]
    out["country"] = [c[1] for c in cc_]
    out["region"] = [ISO_REGION.get(c[0][0], "Other") if c[0] else "Multi-country / global" for c in cc_]

    # plant coordinates: data/plant_coordinates.csv (written by plant_geo.py; edit it by hand to correct a dot)
    coord_file = path.parent / "plant_coordinates.csv"
    if not coord_file.exists():
        try:
            import plant_geo
            plant_geo.build()
        except Exception:  # template missing -> no plant dots, country map still works
            pass
    for c in ("lat", "lon"):
        out[c] = np.nan
    out["loc_type"] = ""
    out["eu_region"] = ""
    if coord_file.exists():
        cf = pd.read_csv(coord_file).dropna(subset=["Latitude", "Longitude"])
        m = cf.set_index("Case ID")
        out["lat"] = out["case_id"].map(m["Latitude"])
        out["lon"] = out["case_id"].map(m["Longitude"])
        if "Location type" in m:
            out["loc_type"] = out["case_id"].map(m["Location type"]).fillna("")
        if "EU region" in m:
            out["eu_region"] = out["case_id"].map(m["EU region"]).fillna("")

    # water reuse (literature): recovered water / greywater / rainwater AND a stated use
    rr = df["Recovered resources"].map(s)
    out["reuse"] = [any_of(a, r"treated water|greywater|grey water|rainwater|reclaimed|recycled water") and reported(b)
                    for a, b in zip(rr, df["Use of recovered resources"])]
    # people served: explicit persons / PE only (households are not converted)
    out["people_raw"] = df["Population equivalent"].map(s)
    out["people"] = out["people_raw"].map(parse_people)

    # parameters (removal %)
    par = pd.read_excel(path, sheet_name="Parameters")
    par = par[par["Case ID"].notna()].copy()
    par["removal"] = par["Removal (%)"].map(parse_removal)
    par["Parameter category"] = par["Parameter category"].map(lambda c: PAR_CAT.get(s(c).strip(), s(c).strip()))
    par = par.rename(columns={"Case ID": "case_id", "Parameter category": "par_category", "Parameter": "parameter"})
    par = par[["case_id", "par_category", "parameter", "removal"]]
    return out.reset_index(drop=True), par


if __name__ == "__main__":
    d, p = load()
    print(len(d), d["study_id"].nunique())
    for c in ["strand", "config", "scale", "status", "treatment", "trl_class", "region", "study_type"]:
        print("\n", d[c].value_counts().to_string())
    for c in ["system_type", "source", "source_detail", "digital", "application", "crosscut", "gaps"]:
        print("\n", d[c].explode().value_counts().to_string())
    print(p["removal"].notna().sum(), p.groupby("par_category")["removal"].agg(["mean", "count"]))
