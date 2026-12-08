"""Turns the app data into text documents for the AI assistant (chat_ai.Index)."""
from pathlib import Path

import pandas as pd

from chat_ai import Index

HERE = Path(__file__).parent
CHALLENGES = HERE / "data" / "challenges_comparison.csv"
MISSING_WORDS = {"", "nan", "none", "not reported", "not known", "not applicable", "no answer", "n/a", "-"}


def val(x, n=600):
    if isinstance(x, (list, tuple, set)):
        x = "; ".join(map(str, x))
    t = " ".join(str(x).split())
    if t.lower() in MISSING_WORDS:
        return ""
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + " …"


def fields(row, spec):
    out = []
    for col, label, n in spec:
        if col in row and val(row[col], n):
            out.append(f"{label}: {val(row[col], n)}")
    return "\n".join(out)


def counts(series, top=15):
    s = series.dropna()
    s = s.explode() if s.map(lambda v: isinstance(v, (list, tuple, set))).any() else s
    s = s.astype(str).str.split(r"\s*;\s*").explode() if s.astype(str).str.contains(";").any() else s.astype(str)
    s = s[~s.str.lower().isin(MISSING_WORDS)]
    return ", ".join(f"{k} {v}" for k, v in s.value_counts().head(top).items())


def challenge_docs():
    if not CHALLENGES.exists():
        return []
    c = pd.read_csv(CHALLENGES)
    lines = [f"{r.theme} ({r.module}): IPLs {r.ipl_pct:.0f}% ({r.ipl_n}/{r.ipl_N}); European literature {r.eu_pct:.0f}% "
             f"({r.eu_n}/{r.eu_N} studies); all literature {r.lit_pct:.0f}% ({r.lit_n}/{r.lit_N}); difference IPL-Europe {r.diff:+.0f} pp"
             for r in c.itertuples()]
    text = ("Challenges coded into 18 themes with the same coding frame for the IPL questionnaires (19 IPLs, manual coding) and "
            "for the literature database (rule-based coding of barriers, operational problems, lessons learned, community "
            "response, failures and reliability fields). Shares are calculated over IPLs / studies that report at least one "
            "challenge. One IPL = 5.3 percentage points; differences below about 10 pp are similar.\n" + "\n".join(lines))
    return [("SUMMARY-CHALLENGES", "Main challenges by module: IPLs vs literature (barriers, problems, comparison)", text)]


# ---------------------------------------------------------------------------- literature app
CASE_SPEC = [("authors", "Authors", 120), ("year", "Year", 10), ("strand", "Strand", 60), ("study_type", "Study type", 80),
             ("city", "City", 80), ("country", "Country", 80), ("system_type", "System type", 150), ("scale", "Scale", 60),
             ("status", "Status", 60), ("water_type", "Water treated", 200), ("source", "Source", 150),
             ("treatment_train", "Treatment train", 400), ("families", "Technology families", 200), ("trl", "TRL", 20),
             ("application", "End uses", 200), ("use_raw", "Use details", 250), ("people", "People / PE served", 40),
             ("capex", "CAPEX", 250), ("opex", "OPEX", 250), ("digital_raw", "Digital tools", 250),
             ("standard_raw", "Quality standards", 250), ("description", "Description", 500),
             ("limitations", "Limitations", 500), ("lessons", "Lessons learned", 400), ("doi", "DOI", 80)]


def review_docs(rev, typ, asp):
    if rev is None or rev.empty:
        return []
    docs = []
    for _, r in rev.iterrows():
        t = [f"Year: {val(r['Year'], 10)}", f"Authors: {val(r.get('Authors'), 150)}", f"Journal: {val(r.get('Journal'), 100)}",
             f"Relevance: {val(r['Relevance'])}", "Typologies: " + "; ".join(r["typologies"]),
             "Aspects assessed: " + "; ".join(r["aspects"]), "Country: " + ", ".join(r["countries"]),
             f"DOI: {val(r.get('DOI'), 80)}"]
        for c in ["System profile", "Treatment trains and critical issues", "Risk / energy / social"]:
            if val(r.get(c), 400):
                t.append(f"{c}: {val(r.get(c), 400)}")
        docs.append((f"WWR-{r['Record_ID']}", f"Wastewater review study: {val(r['Title'], 200)}", "\n".join(x for x in t if not x.endswith(": "))))
    lines = [f"{x}: {int(rev[x].sum())} studies" for x in typ] + [f"Aspect {a}: {int(rev[a].sum())} of {len(rev)} studies" for a in asp]
    gaps = [f"{t} × {a}" for t in typ for a in asp if rev[rev[t] == 1][a].sum() == 0]
    docs.append(("SUMMARY-WWREVIEW", "Wastewater literature review (68 studies, Fedrica): typologies, aspects and gaps",
                 f"{len(rev)} studies ({(rev['Relevance'] == 'Highly Relevant').sum()} highly relevant). " + "\n".join(lines) +
                 "\nGaps (no study): " + "; ".join(gaps)))
    return docs


def build_lit(data, census=None, method=None, scheme=None, review=None):
    docs = review_docs(*review) if review else []
    for _, r in data.iterrows():
        sid, cid = str(r["study_id"]), str(r["case_id"])
        did = cid if cid.startswith(sid) else f"{sid}-{cid}"
        docs.append((did, val(r["title"], 200), fields(r, CASE_SPEC)))
    # summaries
    dims = [("strand", "Strand"), ("system_type", "System type"), ("scale", "Scale"), ("status", "Status"),
            ("source", "Water source"), ("treatment", "Treatment"), ("families", "Technology family"),
            ("application", "End use"), ("trl_class", "TRL class"), ("region", "Region"), ("country", "Country"),
            ("digital", "Digital tools"), ("crosscut", "Cross-cutting data reported")]
    lines = [f"{lab} (number of cases): {counts(data[c], 25)}" for c, lab in dims if c in data]
    dec = (data["year"].dropna().astype(int) // 10 * 10).value_counts().sort_index()
    lines.append("Cases by decade: " + ", ".join(f"{k}s {v}" for k, v in dec.items()))
    for c in ["has_performance", "has_monitoring", "has_risk", "has_operation", "has_recovery"]:
        if c in data:
            lines.append(f"Cases with {c.replace('has_', '')} data: {int(data[c].astype(bool).sum())} of {len(data)}")
    docs.append(("SUMMARY-DB", "Database summary: counts by category (cases)", "\n".join(lines)))
    europe = data[data["region"].astype(str).str.contains("Europe", na=False)] if "region" in data else data.iloc[:0]
    if len(europe):
        docs.append(("SUMMARY-EUROPE", "European cases summary",
                     f"European cases: {len(europe)} ({europe['study_id'].nunique()} studies)\n" +
                     "\n".join(f"{lab}: {counts(europe[c], 20)}" for c, lab in dims if c in europe)))
    if method:
        docs.append(("SUMMARY-METHOD", "Methodology: literature searches and screening",
                     "\n".join(f"{m['strand']}: {m['records']} records screened, {m['relevant']} relevant. Search: {m['search']}. "
                               f"Database: {m['database']}" for m in method) +
                     "\nCategories are coded from the extracted text with keyword rules; TRL from the 'TRL method' sheet."))
    if census is not None and len(census):
        cols = {"dec_systems": "decentralised systems", "dec_pe": "PE served by decentralised systems",
                "ias_systems": "individual systems (IAS)", "ias_pe": "PE in IAS", "small_plants": "UWWTD plants < 2,000 PE",
                "pct_small_plants": "% of UWWTD plants < 2,000 PE", "pct_ias_load": "% of load treated by IAS",
                "pct_reuse": "% treated wastewater reused", "basis": "data basis"}
        for _, r in census.iterrows():
            t = "; ".join(f"{lab}: {r[c]:,.0f}" if isinstance(r[c], (int, float)) and pd.notna(r[c]) and not c.startswith("pct")
                          else f"{lab}: {r[c]:.1f}" if c.startswith("pct") and pd.notna(r[c]) else f"{lab}: {r[c]}"
                          for c, lab in cols.items() if c in r and pd.notna(r[c]))
            docs.append((f"CENSUS-{r['iso3']}", f"Official census {r['country']} (decentralised wastewater, country level)", t))
        tot = census[["dec_systems", "small_plants", "ias_systems"]].sum(numeric_only=True)
        top = census.sort_values("dec_systems", ascending=False).head(10)
        docs.append(("SUMMARY-CENSUS", "Official census of decentralised wastewater in Europe: totals and ranking",
                     f"Europe totals: decentralised systems {tot['dec_systems']:,.0f}; small UWWTD plants < 2,000 PE "
                     f"{tot['small_plants']:,.0f}; individual systems {tot['ias_systems']:,.0f}.\nTop 10 countries by "
                     "decentralised systems: " + ", ".join(f"{r.country} {r.dec_systems:,.0f}" for r in top.itertuples())))
    docs += challenge_docs()
    overview = (f"Literature review database of decentralised water systems: {data['study_id'].nunique()} studies, {len(data)} cases. "
                "Strands (studies): " + ", ".join(f"{k} {v}" for k, v in data.groupby('strand')['study_id'].nunique().items()) +
                f". Years {int(data['year'].min())}–{int(data['year'].max())}. Identifiers: S### = study, C# = case. "
                "Separate wastewater literature review of 68 studies (identifiers WWR-...). Tabs: Overview, Strands, Flows, Patterns, Research gaps, Gap map, World map, Plant maps, Official census, Wastewater review (68 studies), "
                "Technology & TRL, Centralised vs decentralised, IPL comparison, Questions, Methodology, Cases.")
    return Index(docs, overview)


# ---------------------------------------------------------------------------- IPL app
IPL_SPEC = [("city", "City", 60), ("country", "Country", 40), ("partner", "Partner", 120), ("owner", "Owner", 120),
            ("description", "Description", 700), ("climate", "Climate", 80), ("source", "Water sources", 200),
            ("collection", "Collection", 150), ("treatment_type", "Treatment", 300), ("recovery", "Recovery", 200),
            ("status", "Status", 40), ("scale", "Scale", 40), ("trl", "TRL", 10), ("srl", "SRL", 10),
            ("pe", "Population equivalent", 20), ("flow", "Flow", 60), ("rem_bod", "BOD/COD removal %", 20),
            ("rem_tss", "TSS removal %", 20), ("rem_n", "N removal %", 20), ("rem_p", "P removal %", 20),
            ("capex", "CAPEX (EUR)", 40), ("opex", "OPEX (EUR/year)", 40), ("energy", "Energy", 60),
            ("spec_energy", "Specific energy (kWh/m3)", 30), ("reuse_share", "Share reused", 40),
            ("end_use", "End uses", 200), ("users", "Users", 150), ("challenge", "Challenge addressed", 300),
            ("risk_assessment", "Risk assessment", 100), ("revenues", "Revenues", 200), ("num_notes", "Notes", 300),
            ("treatment", "Technology groups", 200), ("digital", "Digital", 150), ("application", "Applications", 150)]


def build_ipl(ipl, qa, themes=None):
    docs = []
    place = {r["ipl"]: f"{val(r['city'])}, {val(r['country'])}" for _, r in ipl.iterrows()}
    for _, r in ipl.iterrows():
        docs.append((r["ipl"], f"{r['ipl']} profile – {val(r['city'])} ({val(r['country'])})", fields(r, IPL_SPEC)))
    for (pid, mod), g in qa[~qa["missing"].astype(bool)].groupby(["ipl", "module"]):
        lines = [f"{q.qid} {val(q.question, 140)}: {val(q.answer, 500)}" for q in g.itertuples() if val(q.answer, 500)]
        if lines:
            docs.append((f"{pid} {mod}", f"{pid} ({place.get(pid, '')}) questionnaire answers, module {mod}", "\n".join(lines)))
    dims = [("country", "Country"), ("scale", "Scale"), ("status", "Status"), ("trl_class", "TRL class"),
            ("source", "Water source"), ("treatment", "Technology"), ("application", "End use"), ("digital", "Digital"),
            ("crosscut", "Data reported")]
    docs.append(("SUMMARY-IPL", "Summary of the 19 IPLs: counts by category (IPLs)",
                 "\n".join(f"{lab} (number of IPLs): {counts(ipl[c])}" for c, lab in dims if c in ipl)))
    if themes:
        lines = []
        for qid, t in themes.items():
            if isinstance(t, dict) and t.get("codes"):
                from collections import Counter
                c = Counter(th for v in t["codes"].values() for th in v)
                who = {th: [f"IPL{k}" for k, v in t["codes"].items() if th in v] for th in c}
                lines.append(f"{qid} {val(t.get('name', ''), 120)}: " +
                             "; ".join(f"{k} {n} ({', '.join(who[k])})" for k, n in c.most_common()))
        if lines:
            docs.append(("SUMMARY-OPEN", "Themes of the open answers (number of IPLs per theme)", "\n".join(lines)))
    try:
        import framework as FW
        lines = [f"{b['num']} {b['label']}: items {', '.join(b['items'])}; coded from {', '.join(b['code_from'])}; "
                 f"described by questions {', '.join(b['questions'])}. Characterisation: {b['char']}" for b in FW.FRAMEWORK]
        lines += [f"Impacts & costs – {l} ({m}): {', '.join(q)}" for l, m, q in FW.CROSSCUT]
        docs.append(("SUMMARY-FRAMEWORK", "SOLUCIR first-level framework and link with the questionnaire questions",
                     "\n".join(lines)))
        for _, r in ipl.iterrows():
            if "fw_1a" in r:
                docs.append((f"{r['ipl']} FRAMEWORK", f"{r['ipl']} ({val(r['city'])}) position in the framework",
                             "\n".join(f"{b['num']} {b['label']}: {', '.join(r[b['key']]) or 'none'}" for b in FW.FRAMEWORK)))
    except Exception:
        pass
    docs += challenge_docs()
    overview = ("SOLUCIR Inspirational Pilots (IPLs): 19 pilot plants with a returned questionnaire (all except IPL3 and IPL20–23). "
                "Questionnaire modules: M1 identification, M2 technical data, M3 circularity, M4 economic & socio-economic, "
                "M5 patterns (barriers, failures), M6 governance & risks, M7 LCA inventory. Missing answers are 'Not known', "
                "'Not applicable' or 'No answer' (never zero).\nIPLs: " +
                "; ".join(f"{r.ipl} {val(r.city)} ({val(r.country)})" for r in ipl.itertuples()))
    return Index(docs, overview)
