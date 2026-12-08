"""SOLUCIR first-level framework (input -> treatment -> digitalisation -> output) and its link with the
IPL questionnaire. Each box of the framework lists
  - the items that the app uses as filters (coded for each IPL from the questionnaire answers),
  - the questions of the questionnaire that describe it (characterisation),
  - the questions used to code its items (source of the filter).
The same table drives the app scheme, the 'Framework & questionnaire' tab and the report figure."""
import re

import pandas as pd

# group: input (red), treatment (green), digital (yellow), output (blue)
FRAMEWORK = [
    {"key": "fw_1a", "num": "1a", "group": "input", "label": "Input – wastewater and rainwater",
     "items": ["Urban wastewater", "Greywater", "Blackwater", "Industrial wastewater", "Rainwater", "Seawater"],
     "code_from": ["Q.12"],
     "questions": ["Q.11", "Q.12", "Q.14", "Q.18", "Q.18a", "Q.28", "Q.28a", "Q.72"],
     "char": "Physical-chemical parameters (TSS, turbidity, pH, T, conductivity, COD, BOD5, TN, TKN, NH4-N, NO3-N, TP, PO4-P), "
             "pathogens, emerging contaminants, catchment area, population equivalent and flow."},
    {"key": "fw_1b", "num": "1b", "group": "input", "label": "Input – drinking water",
     "items": ["Drinking water"], "code_from": ["Q.8", "Q.12"],
     "questions": ["Q.12", "Q.18", "Q.32", "Q.32a"],
     "char": "Supply pressure and baseline flow rate (household water-saving devices)."},
    {"key": "fw_2a", "num": "2a", "group": "treatment", "label": "Water treatments",
     "items": ["Pre-treatment", "Advanced biological / NBS", "Filtration", "Disinfection"],
     "code_from": ["Q.15", "Q.8"],
     "questions": ["Q.15", "Q.18", "Q.19", "Q.20", "Q.21", "Q.22", "Q.23", "Q.24", "Q.25", "Q.26", "Q.27", "Q.29", "Q.30a",
                   "Q.32", "Q.72a", "Q.72b", "Q.72c", "Q.72d", "Q.72e", "Q.72f"],
     "char": "Type of treatment, removal efficiencies, operational parameters (HRT, SRT, OLR, MLSS, DO), type of flow, "
             "substrate, land footprint, external temperature, status, scale and TRL."},
    {"key": "fw_2b", "num": "2c", "group": "treatment", "label": "Biomass – solid management",
     "items": ["Pre-treatment", "Bio-harvesting", "Dewatering / drying", "Settling", "Filter backwashing"],
     "code_from": ["Q.33", "Q.8"],
     "questions": ["Q.33", "Q.75a", "Q.76", "Q.76a", "Q.76b"],
     "char": "Waste streams of the treatment, solids produced, energy consumption and waste disposal to landfill."},
    {"key": "fw_2c", "num": "2b", "group": "treatment", "label": "Devices",
     "items": ["Mechanical", "IoT", "High-efficiency appliances"],
     "code_from": ["Q.8", "Q.14", "Q.28b", "Q.30"],
     "questions": ["Q.14", "Q.18", "Q.28b", "Q.30", "Q.40", "Q.71"],
     "char": "Device type, energy saving, end of life of the device and distance for its disposal; CAPEX and installation."},
    {"key": "fw_2d", "num": "2d", "group": "treatment", "label": "Sludge treatments",
     "items": ["Pre-treatment", "Aerobic digestion", "Anaerobic digestion"],
     "code_from": ["Q.15", "Q.33", "Q.37", "Q.77"],
     "questions": ["Q.33", "Q.37", "Q.74", "Q.74a", "Q.76", "Q.76a", "Q.77"],
     "char": "Sludge production and dry matter, biogas and methane content, energy consumption, sludge disposal."},
    {"key": "fw_3", "num": "3", "group": "digital", "label": "Digitalisation",
     "items": ["Operation", "Monitoring", "Management"],
     "code_from": ["Q.28b", "Q.30"],
     "questions": ["Q.28", "Q.28a", "Q.28b", "Q.29", "Q.30", "Q.31", "Q.48", "Q.49", "Q.50"],
     "char": "KPIs, digital sensors and digitally monitored parameters, optimisation and control tools, data restrictions."},
    {"key": "fw_4a", "num": "4a", "group": "output", "label": "Water output",
     "items": ["Agricultural reuse", "Industrial reuse", "Potable reuse", "Discharge", "Flushing", "Sewage", "Saved water"],
     "code_from": ["Q.16", "Q.33", "Q.35c", "Q.36", "Q.8"],
     "questions": ["Q.16", "Q.35", "Q.35a", "Q.35b", "Q.35c", "Q.35d", "Q.36", "Q.38", "Q.38a", "Q.51", "Q.52", "Q.54",
                   "Q.56c", "Q.58b"],
     "char": "Destination, regulatory compliance, effluent quality, share reused, avoided freshwater, users and social "
             "acceptance; for drinking water: delivered flow, water savings and user satisfaction."},
    {"key": "fw_4b", "num": "4c", "group": "output", "label": "Solid output",
     "items": ["Bio-fertilizer / compost", "Biofuel", "Sewage"],
     "code_from": ["Q.33", "Q.34"],
     "questions": ["Q.33", "Q.34", "Q.35", "Q.41a", "Q.41d"],
     "char": "Biomass quality (moisture, heavy metals, calorific value), composition, % dry matter, disposal distance."},
    {"key": "fw_4c", "num": "4d", "group": "output", "label": "Sludge output",
     "items": ["Landfill / incineration", "P recovery", "Fertilizer / compost", "Energy / biogas"],
     "code_from": ["Q.34", "Q.37", "Q.77"],
     "questions": ["Q.37", "Q.74", "Q.74b", "Q.74c", "Q.77", "Q.77a", "Q.77b", "Q.41c"],
     "char": "Sludge quality (% DM/TSS, heating value, heavy metals, stability) and sludge disposal distance."},
]
# impacts and costs of every step (cross-cutting characterisation of the framework)
CROSSCUT = [
    ("Costs (CAPEX, OPEX, revenues, avoided costs)", "M4", ["Q.40", "Q.41", "Q.41a", "Q.41b", "Q.42", "Q.42a", "Q.42b", "Q.43a", "Q.45"]),
    ("Energy and chemicals", "M7", ["Q.70", "Q.70a", "Q.70b", "Q.73", "Q.73a", "Q.73c", "Q.75"]),
    ("Emissions (N2O, CO2, CH4)", "M7", ["Q.78", "Q.78a", "Q.78b", "Q.78c", "Q.78d"]),
    ("Construction materials (LCA inventory)", "M7", ["Q.69", "Q.69a", "Q.69b", "Q.69c", "Q.69d", "Q.69e", "Q.79"]),
    ("Social acceptance and users", "M4", ["Q.51", "Q.53", "Q.55*", "Q.56*", "Q.56a", "Q.56b*", "Q.57"]),
    ("Governance, barriers and replication", "M5", ["Q.58", "Q.59", "Q.60", "Q.61", "Q.61b*", "Q.61c*", "Q.63*", "Q.64"]),
    ("Risks", "M6", ["Q.65", "Q.65a", "Q.65b", "Q.66", "Q.67", "Q.68"]),
]
GROUP_COLOR = {"input": "#C0392B", "treatment": "#1E9E4A", "digital": "#E3B400", "output": "#1F6FB5"}
BOX = {b["key"]: b for b in FRAMEWORK}

RX = {
    "fw_2a": {"Pre-treatment": r"screen|grit|septic|settl|sediment|first[- ]flush|pre-?treat|equali[sz]|primary|imhoff|grease",
              "Advanced biological / NBS": r"mbr|uasb|anaerob|aerob|biolog|wetland|nature-based|biofilt|activated|reed|mbbr|sbr|"
                                           r"nitrif|egsb|green roof|bioretention|living wall|biofilm",
              "Filtration": r"filtrat|\buf\b|\bnf\b|\bro\b|membrane|sand filter|reverse osmosis|ultrafil|nanofil",
              "Disinfection": r"\buv\b|ultraviolet|chlorin|disinfect|ozon"},
    "fw_2b": {"Pre-treatment": r"screen|grit|first[- ]flush|pre-?treat",
              "Bio-harvesting": r"alga|harvest(?!ing system)|biomass",
              "Dewatering / drying": r"dewater|drying|reed bed|centrifug",
              "Settling": r"settl|sediment|septic|sludge tank|decant",
              "Filter backwashing": r"backwash|flushing water|washwater|cleaning|cip\b"},
    "fw_2c": {"Mechanical": r"vacuum|separation toilet|urine[- ]divert|centrifug|pumping station|pump station|mechanical",
              "IoT": r"\biot\b|sensor|telemetr|smart meter|remote|online monitor|data logger|scada",
              "High-efficiency appliances": r"water[- ]saving|low[- ]flush|efficient (fixture|appliance|device)|vacuum toilet|"
                                            r"shower|aerator"},
    "fw_2d": {"Pre-treatment": r"thicken|centrifug|screen",
              "Aerobic digestion": r"compost|aerobic digest|aerobic stabil",
              "Anaerobic digestion": r"anaerob|digest|biogas|uasb|egsb|fermentation"},
    "fw_4b": {"Bio-fertilizer / compost": r"soil amendment|nutrient|compost|fertili|struvite|urine",
              "Biofuel": r"biogas|energy|biofuel|heat",
              "Sewage": r"sewer"},
    "fw_4c": {"Landfill / incineration": r"landfill|incinerat",
              "P recovery": r"phosph|struvite|p[- ]recovery",
              "Fertilizer / compost": r"compost|agricultural (application|reuse)|fertigation|fertili",
              "Energy / biogas": r"anaerobic digestion|biogas"},
}
NEG = r"no conventional|no waste streams|no sludge|not known|no answer|not applicable"


def _txt(w, qids):
    return " ".join(str(w.get(q, "")) for q in qids if str(w.get(q, "")) not in ("nan", "None")).lower()


def code_ipl(w):
    """w: dict QID -> answer of one IPL. Returns {box key: [items]}"""
    out = {}
    src = [x.strip() for x in str(w.get("Q.12", "")).split(";")]
    mp = {"Municipal Wastewater": "Urban wastewater", "Greywater": "Greywater", "Blackwater": "Blackwater",
          "Industrial": "Industrial wastewater", "Rainwater": "Rainwater", "Seawater": "Seawater"}
    out["fw_1a"] = [mp[s] for s in src if s in mp]
    t1b = _txt(w, ["Q.8", "Q.12"])
    out["fw_1b"] = ["Drinking water"] if re.search(r"drinking[- ]water (saving|supply|network)|tap water|water[- ]saving device", t1b) else []
    for key in ["fw_2a", "fw_2b", "fw_2c", "fw_2d", "fw_4b", "fw_4c"]:
        t = _txt(w, BOX[key]["code_from"])
        if key in ("fw_2b", "fw_2d", "fw_4b", "fw_4c"):
            t = re.sub(r"[^.]*(" + NEG + r")[^.]*\.?", " ", t)
        out[key] = [it for it, rx in RX[key].items() if re.search(rx, t)]
    if str(w.get("Q.37", "")) == "Anaerobic digestion/biogas" and "Anaerobic digestion" not in out["fw_2d"]:
        out["fw_2d"].append("Anaerobic digestion")
    t36 = _txt(w, ["Q.36", "Q.16"])
    t4 = _txt(w, ["Q.33", "Q.8", "Q.35"])
    a = []
    if re.search(r"agricultur|irrigation|gardening", t36):
        a.append("Agricultural reuse")
    if re.search(r"industrial", t36):
        a.append("Industrial reuse")
    if re.search(r"potable reuse|drinking water production|potable water production|desalinat", t4 + " " + t36):
        a.append("Potable reuse")
    if re.search(r"discharged? (directly )?(to|into) (the )?(river|sea|surface|receiving|environment|natural|soil|ground)|"
                 r"infiltrat|surface water|receiving (water|body)|groundwater recharge", t4):
        a.append("Discharge")
    if "toilet flushing" in t36:
        a.append("Flushing")
    if re.search(r"sewer", t4):
        a.append("Sewage")
    if "Rainwater" in src or re.search(r"^\s*\d", str(w.get("Q.35c", ""))):
        a.append("Saved water")
    out["fw_4a"] = [i for i in BOX["fw_4a"]["items"] if i in a]
    return out


def add_columns(ipl, qa, digital_col="digital"):
    """adds one list column per framework box to the IPL table"""
    wide = qa.pivot_table(index="ipl", columns="qid", values="answer", aggfunc="first")
    rows = {i: code_ipl(wide.loc[i].to_dict()) if i in wide.index else {} for i in ipl["ipl"]}
    for b in FRAMEWORK:
        if b["key"] == "fw_3":
            ipl["fw_3"] = ipl[digital_col] if digital_col in ipl else [[] for _ in range(len(ipl))]
        else:
            ipl[b["key"]] = [rows[i].get(b["key"], []) for i in ipl["ipl"]]
    return ipl


def question_table(qa, ipls=None):
    """long table: box, QID, module, question, number of IPLs that answered (not missing)"""
    q = qa if ipls is None else qa[qa["ipl"].isin(ipls)]
    n_ipl = q["ipl"].nunique()
    ans = q[~q["missing"].astype(bool)].groupby("qid")["ipl"].nunique()
    meta = q.drop_duplicates("qid").set_index("qid")
    rows = []
    for b in FRAMEWORK:
        for qid in b["questions"]:
            if qid in meta.index:
                rows.append({"box": f"{b['num']} {b['label']}", "num": b["num"], "group": b["group"], "qid": qid,
                             "module": meta.loc[qid, "module"], "question": meta.loc[qid, "question"],
                             "answered": int(ans.get(qid, 0)), "n": n_ipl, "role": "filter + description"
                             if qid in b["code_from"] else "description"})
    for lab, mod, qids in CROSSCUT:
        for qid in qids:
            if qid in meta.index:
                rows.append({"box": f"Impacts & costs · {lab}", "num": "C", "group": "crosscut", "qid": qid, "module": mod,
                             "question": meta.loc[qid, "question"], "answered": int(ans.get(qid, 0)), "n": n_ipl,
                             "role": "description"})
    return pd.DataFrame(rows)


def module_matrix(qa):
    """box x module: number of linked questions"""
    t = question_table(qa)
    t["mod"] = t["module"].astype(str).str[:2]
    return t.pivot_table(index="box", columns="mod", values="qid", aggfunc="count", fill_value=0)
