"""
SOLUCIR dashboard - literature search methodology and IPL comparison (data and rules).

METHOD holds the screening numbers of the three literature strands (from the SOLUCIR report
'Decentralised water and wastewater systems in Europe' and the review databases); the number of
extracted studies is counted live from the database.  ipl_rows() / ipl_removal() compare the
19 coded SOLUCIR IPLs (data/ipl_coded.csv, from SOLUCIR_Literature_Comparison.xlsx) with the
literature cases of the current dashboard selection.
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

import data_prep as dp

HERE = Path(__file__).parent

METHOD = [
    {"strand": "Water reuse", "records": 566, "relevant": 187,
     "search": "Scopus / Web of Science / grey literature on decentralised water reuse (master dataset; 'SEM Inclusi 2020+' = 187 included)",
     "database": "water_reuse_MASTER_dataset (566 papers) -> SOLUCIR thesis database S001-S142"},
    {"strand": "Wastewater treatment", "records": 677, "relevant": 365,
     "search": "Search A: decentralised / small-scale wastewater treatment in Europe (highly + partially relevant = 365)",
     "database": "SOLUCIR_Database_Wastewater_final (Literature_database, census sheets UWWTD / IAS / maps)"},
    {"strand": "Drinking water supply", "records": 497, "relevant": 301,
     "search": "Decentralised drinking-water supply: private wells and springs, small community supplies, rainwater harvesting, "
               "small-scale desalination (129 highly + 172 partially relevant = 301)",
     "database": "SOLUCIR_Database_DrinkingWater_final (Relevant_studies, Search_flow)"},
]

STEPS = [
    ("1 · Search and screening", "Three structured searches (water reuse, decentralised wastewater, decentralised drinking water). "
     "Records were de-duplicated and screened on title / abstract and full text; relevance was graded highly / partially relevant."),
    ("2 · Full-text extraction", "Every included study was read in full and coded in the 87-field template of the SOLUCIR "
     "questionnaire (modules M1-M7: general data, technical characteristics, performance, economics, operation, social and "
     "regulatory aspects, environmental indicators). One row per case (a study can describe several systems). Quantitative "
     "results go to the Parameters sheet; the page or table behind key values to the Extraction evidence sheet."),
    ("3 · Harmonisation", "Missing information is written 'Not reported' / 'Not applicable' and never counted as zero. Terms follow "
     "the report glossary and the questionnaire dropdowns (Field dictionary sheet)."),
    ("4 · Coding for the dashboard", "Keyword rules in data_prep.py assign each case to the conceptual scheme (configuration, "
     "a water sources, b treatment barriers, c digital support, d applications, cross-cutting factors), to a literature strand and to "
     "one or more decentralised system types. The Cases tab and the CSV download show every coded case."),
    ("5 · TRL classification", "EU Horizon 2020 TRL scale; recorded values kept, otherwise derived from status and scale or from the "
     "least mature technology family (sheet 'TRL method', script trl_classify.py)."),
    ("6 · Gap coding and comparison", "Seven research gaps (G1-G7) scored 0-2 per case (gap_map.py); comparison of the literature "
     "with the 19 SOLUCIR IPLs on the same categories (IPL comparison tab)."),
]


def method_rows(data):
    ext = data.groupby("strand")["study_id"].nunique()
    cases = data.groupby("strand")["case_id"].nunique()
    out = []
    for m in METHOD:
        r = dict(m)
        r["extracted"] = int(ext.get(m["strand"], 0))
        r["cases"] = int(cases.get(m["strand"], 0))
        r["coverage"] = r["extracted"] / r["relevant"] * 100 if r["relevant"] else np.nan
        out.append(r)
    return out


# ---------------------------------------------------------------------------- IPLs
def load_ipl(path=HERE / "data" / "ipl_coded.csv"):
    if not Path(path).exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def _ipl_share(ipl, cols):
    """share of IPLs with value 1 in each column, among IPLs with data in that block"""
    block = ipl[cols].apply(pd.to_numeric, errors="coerce")
    den = int(block.notna().any(axis=1).sum())
    return {c: (int((block[c] == 1).sum()), den) for c in cols}


def _lit_share(d, masks):
    den = len(d)
    return {k: (int(m.sum()), den) for k, m in masks.items()}


BLOCKS = {
    "water": "Type of water treated", "scale": "Scale of implementation", "status": "Operational status",
    "trl": "Technology readiness level", "use": "Use of the recovered water", "report": "Economic and energy data reported",
}


def ipl_rows(ipl, d, block):
    """-> list of (category, ipl_pct, ipl_n, ipl_den, lit_pct, lit_n, lit_den)"""
    if ipl.empty or d.empty:
        return []
    has = lambda col, v: d[col].map(lambda x: v in x)
    if block == "water":
        lit_den = d[~d["source_detail"].map(lambda x: x == ["Not reported"])]
        has = lambda col, v: lit_den[col].map(lambda x: v in x)
        pairs = [("Municipal wastewater", "W: Municipal wastewater", has("source_detail", "Municipal wastewater")),
                 ("Greywater", "W: Greywater", has("source_detail", "Greywater")),
                 ("Blackwater / source-separated", "W: Blackwater", has("source_detail", "Blackwater / source-separated")),
                 ("Industrial wastewater", "W: Industrial wastewater", has("source_detail", "Industrial wastewater")),
                 ("Rainwater / stormwater", "W: Rainwater / stormwater", has("source_detail", "Rainwater / stormwater")),
                 ("Seawater / brackish", "W: Seawater / brackish", has("source_detail", "Seawater / brackish"))]
        base_ = lit_den
    elif block == "scale":
        base_ = d[d["scale"] != "Not reported / n.a."]
        sc = base_["scale"]
        pairs = [("Building / household", "S: Building / household", sc.isin(["Household", "Building"])),
                 ("District / neighbourhood", "S: District / neighbourhood", sc.isin(["Neighbourhood / cluster", "Community / district"])),
                 ("Industrial site", "S: Industrial site", sc == "Industrial / commercial site"),
                 ("Pilot", "S: Pilot (scale not specified)", sc == "Pilot")]
    elif block == "status":
        base_ = d[d["status"] != "Not reported / n.a."]
        st = base_["status"]
        ist = ipl["Operational status"].fillna("")
        rows = []
        for lab, ip, li in [("In operation", "In operation", "Operational"), ("Pilot / demonstration", "Pilot", "Pilot / demonstration"),
                            ("Planned", "Planned", "Planned"), ("Under construction", "construction", "Under construction")]:
            n_i = int(ist.str.contains(ip, case=False).sum()); n_l = int((st == li).sum())
            rows.append((lab, n_i / len(ipl) * 100, n_i, len(ipl), n_l / max(len(base_), 1) * 100, n_l, len(base_)))
        return rows
    elif block == "trl":
        base_ = d.dropna(subset=["trl"])
        t = base_["trl"]; it = pd.to_numeric(ipl["TRL"], errors="coerce").dropna()
        rows = []
        for lab, lo, hi in [("TRL 1-4", 1, 4), ("TRL 5-6", 5, 6), ("TRL 7-9", 7, 9)]:
            n_i = int(it.between(lo, hi).sum()); n_l = int(t.between(lo, hi).sum())
            rows.append((lab, n_i / max(len(it), 1) * 100, n_i, len(it), n_l / max(len(base_), 1) * 100, n_l, len(base_)))
        return rows
    elif block == "use":
        base_ = d[~d["application"].map(lambda x: x == ["Not reported"])]
        a = base_["application"]
        pairs = [("Urban (incl. toilet flushing)", "U: Toilet flushing", a.map(lambda x: "Urban uses" in x)),
                 ("Irrigation / agriculture", "U: Irrigation / agriculture", a.map(lambda x: "Agricultural uses" in x)),
                 ("Industrial use", "U: Industrial use", a.map(lambda x: "Industrial uses" in x)),
                 ("Potable use", "U: Potable use", a.map(lambda x: "Potable uses" in x))]
    elif block == "report":
        base_ = d
        pairs = [("CAPEX reported", "CAPEX reported", d["capex"].map(dp.reported)),
                 ("OPEX reported", "OPEX reported", d["opex"].map(dp.reported)),
                 ("Energy data reported", "Energy data reported", d["cc_Emissions"])]
    else:
        return []
    ish = _ipl_share(ipl, [p[1] for p in pairs])
    rows = []
    for lab, col, mask in pairs:
        n_i, den_i = ish[col]
        n_l, den_l = int(mask.sum()), len(base_)
        rows.append((lab, n_i / max(den_i, 1) * 100, n_i, den_i, n_l / max(den_l, 1) * 100, n_l, den_l))
    return rows


REMOVAL = [("BOD/COD", "BOD/COD removal (%)", r"^(bod|cod)", 92),
           ("TSS", "TSS removal (%)", r"^(tss|suspended solids|ss\b)", None),
           ("Total nitrogen", "TN removal (%)", r"^(tn\b|total nitrogen|total n\b)", 45),
           ("Total phosphorus", "TP removal (%)", r"^(tp\b|total phosphorus|total p\b|p$)", 81)]


def ipl_removal(ipl, par, d):
    """median removal per parameter: IPLs vs literature cases of the selection (one value per case = case median)"""
    p = par[par["case_id"].isin(d["case_id"])].dropna(subset=["removal"])
    rows = []
    for lab, col, rx, review in REMOVAL:
        iv = pd.to_numeric(ipl.get(col, pd.Series(dtype=float)), errors="coerce").dropna() if not ipl.empty else pd.Series(dtype=float)
        lv = p[p["parameter"].str.lower().str.strip().str.match(rx)]
        lv = lv[(lv["removal"] >= 0)].groupby("case_id")["removal"].median()
        rows.append((lab, float(iv.median()) if len(iv) else np.nan, int(len(iv)),
                     float(lv.median()) if len(lv) else np.nan, int(len(lv)), review))
    return rows
