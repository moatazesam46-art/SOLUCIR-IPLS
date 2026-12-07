"""
SOLUCIR IPL dashboard - data loader.

Reads the harmonised questionnaire workbook (data/SOLUCIR_IPL_analysis.xlsx, 19 IPLs) and returns
  IPL : one row per IPL with coded columns (same idea as data_prep.load() for the literature)
  QA  : long table of every answer (IPL, module, QID, question, type, answer) for the module and profile views
  TH  : coded open answers (themes per question, data/ipl_open_themes.json)

All values come from the workbook (MASTER = harmonised final answers; NUMBERS = typed numbers;
EVIDENCE DATA = technologies and evidence flags; IPL TEXTS = short analysis per plant).
"Not known", "Not applicable" and "No answer" are kept as categories and never counted as zero.
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
FILE = HERE / "data" / "SOLUCIR_IPL_analysis.xlsx"
THEMES = HERE / "data" / "ipl_open_themes.json"

MISSING = ["Not known", "Not applicable", "No answer"]
MODULES = {"M1": "M1 · General information", "M2": "M2 · Technical characteristics", "M3": "M3 · Resource recovery",
           "M4": "M4 · Economic & social", "M5": "M5 · Operation & governance (interview)", "M6": "M6 · Risks",
           "M7": "M7 · Environmental (LCA inventory)"}

TECHS = ["Membrane (UF/NF/RO/MBR)", "Anaerobic treatment (UASB/AnMBR/AD)", "Nature-Based solutions", "Source separation",
         "Rainwater harvesting", "Desalination"]
TECH_SHORT = {"Membrane (UF/NF/RO/MBR)": "Membrane", "Anaerobic treatment (UASB/AnMBR/AD)": "Anaerobic",
              "Nature-Based solutions": "Nature-based", "Source separation": "Source separation",
              "Rainwater harvesting": "Rainwater harvesting", "Desalination": "Desalination"}
OUTCOMES = ["Removal performance (Q.19-Q.23)", "Water quality monitoring (Q.28)", "Water reuse share (Q.35a)",
            "Resource recovery (beyond water) (Q.34)", "Energy use (Q.70b/Q.73a)", "CAPEX (Q.40)", "OPEX (Q.41)",
            "Economic benefits (Q.42)", "Local jobs (Q.53)", "Social acceptance (Q.58b)", "Governance / policy (Q.58)",
            "Risk assessment (Q.65 = Yes)", "Climate resilience (Q.58a)", "Replicability (Q.61b*)", "LCA inventory (M7) (≥ 50% of M7 items)"]

# conceptual scheme of the SOLUCIR app (same structure as the literature app)
SCHEME = {
    "country": {"label": "Country", "items": ["Spain", "Greece", "Germany", "Netherlands", "France"]},
    "scale": {"label": "Scale of implementation", "items": ["Building", "District/Neighborhood", "Urban", "Regional"]},
    "source": {"label": "Water sources", "letter": "a",
               "items": ["Municipal Wastewater", "Greywater", "Blackwater", "Rainwater", "Industrial", "Seawater"]},
    "treatment": {"label": "Treatment technologies", "letter": "b", "items": [TECH_SHORT[t] for t in TECHS]},
    "digital": {"label": "Digital support", "letter": "c", "items": ["Operation", "Monitoring", "Management"],
                "sub": {"Operation": "Process control / automation", "Monitoring": "Online sensors",
                        "Management": "SCADA / decision support"}},
    "application": {"label": "End uses / recovered resources", "letter": "d",
                    "items": ["Toilet flushing", "Agriculture / irrigation", "Gardening / urban green", "Industrial use",
                              "Energy / heat", "Nutrients / soil"]},
    "crosscut": {"label": "Data reported", "items": ["Costs", "Energy", "Legislation", "Social acceptance"]},
}
DIMENSIONS = {"country": ("Country", False), "scale": ("Scale", False), "source": ("a · Water sources", True),
              "treatment": ("b · Technologies", True), "digital": ("c · Digital support", True),
              "application": ("d · End uses", True), "crosscut": ("Data reported", True), "status": ("Operational status", False),
              "trl_class": ("TRL class", False), "climate": ("Climate zone", False), "org": ("Organisation type", False)}

# approximate coordinates (GPS of Q.9 when given, otherwise the town; Berlin sites slightly offset)
COORD = {"IPL1": (41.52, 2.20), "IPL2": (41.132, 1.360), "IPL4": (41.98, 2.82), "IPL5": (37.88, 23.93), "IPL6": (39.238, 25.997),
         "IPL7": (37.45, 25.40), "IPL8": (37.444, 25.398), "IPL9": (37.530, 25.180), "IPL10": (37.562, 25.225),
         "IPL11": (52.53, 13.38), "IPL12": (52.49, 13.45), "IPL13": (53.579, 10.133), "IPL14": (52.408, 13.354),
         "IPL15": (52.380, 13.246), "IPL16": (50.866, 6.063), "IPL17": (52.030, 5.083), "IPL18": (47.050, 2.332),
         "IPL19": (45.836, 1.241), "IPL24": (41.95, 2.84)}


def s(x):
    return "" if x is None or (isinstance(x, float) and np.isnan(x)) else str(x).strip()


def is_missing(v):
    return s(v) in MISSING or s(v) == ""


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return np.nan


def split_multi(v):
    t = s(v)
    if not t or t in MISSING:
        return []
    return [x.strip() for x in t.split(";") if x.strip()]


def _digital(row):
    """c Digital support coded from Q.28b (sensors) and Q.30 (optimisation / control tools)"""
    t28, t30 = s(row.get("Q.28b")).lower(), s(row.get("Q.30")).lower()
    out = []
    neg = r"^(none|no|nothing|not known|no answer|not applicable|-)\b"
    if t30 and not re.match(neg, t30) and re.search(r"plc|automat|control|valve|timer|float|optimi|setpoint|regulat", t30):
        out.append("Operation")
    if t28 and not re.match(neg, t28) and not re.search(r"nothing being monitored|no (online|digital) sensor", t28):
        out.append("Monitoring")
    if re.search(r"scada|dashboard|digital twin|decision|platform|cloud|remote|telemetr|data logger|web", t28 + " " + t30):
        out.append("Management")
    return out


APP_MAP = [("Toilet flushing", r"toilet"), ("Agriculture / irrigation", r"agricultur|irrigat"),
           ("Gardening / urban green", r"garden|green|landscap"), ("Industrial use", r"industr"),
           ("Energy / heat", r"heat|energy|biogas"), ("Nutrients / soil", r"nutrient|soil|fertil")]


def _applications(row):
    t = s(row.get("Q.36")) + "; " + s(row.get("Q.16")) + "; " + s(row.get("Q.34"))
    return [lab for lab, rx in APP_MAP if re.search(rx, t, re.I)]


def load(path=FILE):
    xl = pd.ExcelFile(path)
    m = pd.read_excel(xl, sheet_name="MASTER", header=None)
    head = m.iloc[3].tolist()
    received = m.iloc[2].tolist()
    ipl_cols = [i for i in range(4, len(head)) if str(head[i]).startswith("IPL") and received[i] == "Yes"]
    body = m.iloc[4:]
    body = body[body[1].notna()]
    # long table of answers
    qa = []
    for _, r in body.iterrows():
        for i in ipl_cols:
            qa.append({"ipl": head[i], "module": r[0], "qid": r[1], "question": s(r[2]), "type": s(r[3]), "answer": s(r[i])})
    QA = pd.DataFrame(qa)
    QA["missing"] = QA["answer"].map(is_missing)
    wide = QA.pivot_table(index="ipl", columns="qid", values="answer", aggfunc="first")

    nb = pd.read_excel(xl, sheet_name="NUMBERS", header=3)
    nb = nb[nb["Plant"].astype(str).str.match(r"IPL\d+$") & (nb["Received"] == "Yes")].set_index("Plant")
    ev = pd.read_excel(xl, sheet_name="EVIDENCE DATA", header=3)
    ev = ev[ev["Plant"].astype(str).str.match(r"IPL\d+$") & (ev["Received"] == "Yes")].set_index("Plant")
    tx = pd.read_excel(xl, sheet_name="IPL TEXTS", header=3)
    tx = tx[tx["Plant"].astype(str).str.match(r"IPL\d+$")].set_index("Plant")

    rows = []
    for ipl in sorted(wide.index, key=lambda x: int(x[3:])):
        w = wide.loc[ipl].to_dict()
        n = nb.loc[ipl] if ipl in nb.index else pd.Series(dtype=object)
        e = ev.loc[ipl] if ipl in ev.index else pd.Series(dtype=object)
        trl = num(w.get("Q.26"))
        tech = [TECH_SHORT[t] for t in TECHS if num(e.get(t)) == 1]
        cc = []
        if not is_missing(w.get("Q.40")) or not is_missing(w.get("Q.41")):
            cc.append("Costs")
        if pd.notna(num(n.get("Energy used (kWh/year)"))):
            cc.append("Energy")
        if s(w.get("Q.38")) == "Yes" or pd.notna(num(w.get("Q.63*"))):
            cc.append("Legislation")
        if pd.notna(num(w.get("Q.56*"))) or not is_missing(w.get("Q.58b")):
            cc.append("Social acceptance")
        lat, lon = COORD.get(ipl, (np.nan, np.nan))
        rows.append({
            "ipl": ipl, "num": int(ipl[3:]), "city": s(w.get("Q.2")), "country": s(w.get("Q.3")), "partner": s(w.get("Q.4")),
            "owner": s(w.get("Q.5")), "org": s(w.get("Q.7")) or "No answer", "description": s(w.get("Q.8")),
            "climate": s(w.get("Q.10")), "lat": lat, "lon": lon,
            "source": split_multi(w.get("Q.12")), "collection": split_multi(w.get("Q.14")),
            "treatment_type": split_multi(w.get("Q.15")), "recovery": split_multi(w.get("Q.16")),
            "storage": split_multi(w.get("Q.17")), "status": s(w.get("Q.24")) or "No answer", "scale": s(w.get("Q.25")) or "No answer",
            "trl": trl, "trl_class": ("Not known" if np.isnan(trl) else "TRL 1-4" if trl <= 4 else "TRL 5-6" if trl <= 6 else "TRL 7-9"),
            "srl": num(w.get("Q.44")), "monitored": split_multi(w.get("Q.28")), "resources": split_multi(w.get("Q.34")),
            "reuse_share": s(w.get("Q.35a")), "reuse_use": s(w.get("Q.35b")), "end_use": split_multi(w.get("Q.36")),
            "compliance": s(w.get("Q.38")), "users": s(w.get("Q.51")), "water_security": s(w.get("Q.52")),
            "sanitation": s(w.get("Q.54")), "baseline": s(w.get("Q.32")), "challenge": s(w.get("Q.64")),
            "alternative": s(w.get("Q.64b")), "risk_assessment": s(w.get("Q.65")), "risks_reduced": split_multi(w.get("Q.66")),
            "energy_source": s(w.get("Q.70")), "revenues": split_multi(w.get("Q.41a")), "avoided": split_multi(w.get("Q.42")),
            "s_failure": num(w.get("Q.55*")), "s_awareness": num(w.get("Q.56*")), "s_involvement": num(w.get("Q.56b*")),
            "s_replication": num(w.get("Q.61b*")), "s_operator": num(w.get("Q.61c*")), "s_regulation": num(w.get("Q.63*")),
            "pe": num(n.get("PE (p.e.) Q.11")), "pe_class": s(n.get("PE class")), "flow": num(n.get("Flow (m³/d) Q.18/Q.72")),
            "rem_bod": num(n.get("BOD/COD removal (%) Q.19")), "rem_tss": num(n.get("TSS removal (%) Q.20")),
            "rem_n": num(n.get("N removal (%) Q.22")), "rem_p": num(n.get("P removal (%) Q.23")),
            "capex": num(n.get("CAPEX (€) Q.40")), "opex": num(n.get("OPEX (€/year) Q.41")),
            "energy": num(n.get("Energy used (kWh/year)")), "spec_energy": num(n.get("Specific energy used (kWh/m³)")),
            "num_notes": s(n.get("Notes")),
            "treatment": tech, "digital": _digital(w), "application": _applications(w), "crosscut": cc,
            "evidence": [o for o in OUTCOMES if num(e.get(o)) == 1], "tech_source": s(e.get("Technology source")),
            "analysis": s(tx.loc[ipl, "Analysis"]) if ipl in tx.index else "",
        })
    IPL = pd.DataFrame(rows)
    IPL["label"] = IPL["ipl"] + " · " + IPL["city"].str.split(",").str[0]
    TH = json.load(open(THEMES, encoding="utf-8")) if THEMES.exists() else {}
    return IPL, QA, TH


def apply_filters(d, f):
    out = d
    for col, vals in (f or {}).items():
        if not vals or col not in out.columns:
            continue
        if isinstance(out[col].iloc[0], list):
            out = out[out[col].map(lambda x: any(v in x for v in vals))]
        else:
            out = out[out[col].isin(vals)]
    return out


def answer_counts(qa, qid, ipls):
    """counts of the answers of one closed / multi-choice question (multi-choice split on ';'); missing kept apart"""
    sub = qa[(qa["qid"] == qid) & qa["ipl"].isin(ipls)]
    vals = []
    for a, typ in zip(sub["answer"], sub["type"]):
        if typ.startswith("Multi") and a not in MISSING:
            vals += [x.strip() for x in a.split(";") if x.strip()]
        else:
            vals.append(a or "No answer")
    c = pd.Series(vals, dtype=object).value_counts()
    return c


if __name__ == "__main__":
    IPL, QA, TH = load()
    pd.set_option("display.width", 200)
    print(IPL[["ipl", "country", "scale", "status", "trl", "treatment", "digital", "application", "crosscut"]].to_string())
    print(len(QA), QA["missing"].mean().round(2), len(TH))
