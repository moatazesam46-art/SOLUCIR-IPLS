"""
SOLUCIR dashboard - research-gap map (G1-G7 bubble matrix).

Same idea as the "Mappa dei gap" chart: every case is scored 0 / 1 / 2 on seven
research gaps (0 = gap absent, 1 = partial, 2 = strong). The bubble matrix then
crosses the gaps with one dimension of the scheme (reuse application, region,
treatment barrier, ...):

    bubble size   = number of cases with that gap (score 1 or 2)
    bubble colour = mean gap score of all cases in the column (0-2)

The scores are computed from the extracted fields of the database with the
rules in GAP_DEFS below (also listed in README.md), so they update when the
Excel file changes.

Used in two ways:
  * inside the Dash app  -> tab "Gap map (G1-G7)" (see app.py)
  * on its own           -> python gap_map.py
                            writes gap_map.html (stand-alone page, no server)
                            and gap_codes.csv (score of every case, to check)
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import data_prep as dp  # noqa: E402

HERE = Path(__file__).parent

# ----------------------------------------------------------------------------
# gap definitions (label, short description of the 0 / 1 / 2 rule)
# ----------------------------------------------------------------------------
GAPS = ["G1", "G2", "G3", "G4", "G5", "G6", "G7"]
GAP_DEFS = {
    "G1": ("G1 · Combination",
           "Integration of sources, treatment steps, uses and resource recovery. Signals: >=2 water sources; "
           "combined grey + NBS train or >=3 technology families; >=2 reuse applications; resource recovery beyond water. "
           "0 = 2+ signals, 1 = one signal, 2 = none."),
    "G2": ("G2 · Scale & TRL",
           "Maturity and scale of the evidence. 0 = TRL 7-9 and not a pilot; 1 = TRL 4-6 or pilot scale; "
           "2 = TRL 1-3 or no TRL (reviews, not classifiable)."),
    "G3": ("G3 · Fit-for-purpose",
           "Treatment matched to the end use quality. 0 = reuse application reported and compliance with standards "
           "assessed (yes / partially / no); 1 = application and a quality standard/target named, compliance not assessed; "
           "2 = otherwise."),
    "G4": ("G4 · Geographic context",
           "Local context and transferability. 0 = specific country and climate zone or transferability reported; "
           "1 = only one of the two; 2 = neither."),
    "G5": ("G5 · Building integration",
           "Integration in buildings / urban fabric. 0 = decentralised and collection & storage systems described; "
           "1 = decentralised without that detail, or centralised with collection & storage described; 2 = otherwise."),
    "G6": ("G6 · WEE nexus",
           "Water-energy-environment (WEE) nexus. "
           "Signals: energy data (electricity use, energy recovered or energy source); emissions (GHG); resource "
           "recovery or water savings. 0 = 2+ signals, 1 = one signal, 2 = none."),
    "G7": ("G7 · Reporting",
           "Completeness of reporting. Signals: treatment performance, costs, digital monitoring, operation & reliability, "
           "risk assessment. 0 = 4-5 signals, 1 = 2-3, 2 = 0-1."),
}
GAP_LABEL = {g: GAP_DEFS[g][0] for g in GAPS}

# column dimensions of the matrix (key in DATA, label)
COL_DIMS = {
    "application": "Application / end use (d)",
    "strand": "Literature strand",
    "system_type": "Decentralised system type",
    "region": "Region",
    "treatment": "Treatment barrier (b)",
    "config": "System configuration",
    "source": "Water source (a)",
    "scale": "Implementation scale",
    "trl_class": "TRL class",
    "study_type": "Study type",
}
SHORT = {  # shorter tick labels
    "Engineered (grey) solutions": "Engineered (grey)", "Nature-based solutions": "Nature-based",
    "Combined treatment trains": "Combined", "Middle East & North Africa": "MENA",
    "Multi-country / global": "Global / multi", "Sub-Saharan Africa": "Sub-Saharan Afr.",
    "Development (TRL 4-6)": "TRL 4-6", "Deployment (TRL 7-9)": "TRL 7-9", "Research (TRL 1-3)": "TRL 1-3",
    "Not reported / n.a.": "Not reported", "Industrial / commercial site": "Industrial site",
    "Neighbourhood / cluster": "Neighbourhood", "Community / district": "Community",
}
EXTRA_COLS = ["Climate zone", "Transferability and climate", "Compliance with standards", "Standard and application",
              "Collection and storage systems", "Electricity use (value, unit, period)", "Energy recovered",
              "Energy source and renewable share", "Water savings (m3/year)"]

# colour scale for the mean gap score 0 -> 2 (pale = little gap, dark = strong gap)
SCALE = [[0.0, "#f2fbfa"], [0.25, "#a6e1d9"], [0.5, "#21A0C3"], [0.75, "#7A5DC7"], [1.0, "#4b2a8f"]]  # SOLUCIR palette


# ----------------------------------------------------------------------------
# coding
# ----------------------------------------------------------------------------
def _three(k, hi, lo):
    """k signals -> 0 if k >= hi, 1 if k >= lo, else 2"""
    return 0 if k >= hi else 1 if k >= lo else 2


def add_gap_codes(d, path=dp.DEFAULT_FILE):
    """Return a copy of DATA with columns G1..G7 (0/1/2), gap_total, gap_open (gaps scored 1-2) and gap_strong (scored 2)."""
    d = d.copy()
    lit = pd.read_excel(path, sheet_name="Literature dataset", header=1)
    lit = lit[lit["Case ID"].notna()].copy()
    lit["case_id"] = lit["Case ID"].astype(str)
    ex = lit.set_index("case_id")[[c for c in EXTRA_COLS if c in lit]].reindex(d["case_id"])
    ex.index = d.index
    rep = {c: ex[c].map(dp.reported) if c in ex else pd.Series(False, index=d.index) for c in EXTRA_COLS}

    # G1 combination
    s1 = (d["source"].map(lambda v: len([x for x in v if x != "Not reported"]) >= 2).astype(int)
          + ((d["treatment"] == "Combined treatment trains") | (d["families"].map(lambda v: len([x for x in v if x != "Not specified"]) >= 3))).astype(int)
          + d["application"].map(lambda v: len([x for x in v if x != "Not reported"]) >= 2).astype(int)
          + pd.Series(d["has_recovery"], index=d.index).astype(int))
    d["G1"] = s1.map(lambda k: _three(k, 2, 1))

    # G2 scale & TRL
    def g2(trl, scale):
        if np.isnan(trl) or trl <= 3:
            return 2
        if trl <= 6 or scale == "Pilot":
            return 1
        return 0
    d["G2"] = [g2(t, s) for t, s in zip(d["trl"], d["scale"])]

    # G3 fit-for-purpose
    app_rep = d["application"].map(lambda v: v != ["Not reported"])
    assessed = ex["Compliance with standards"].map(lambda x: bool(re.match(r"\s*(yes|partial|no\b|non-?compl)", dp.s(x), re.I)))
    std = rep["Standard and application"]
    d["G3"] = np.where(app_rep & assessed, 0, np.where(app_rep & std, 1, 2))

    # G4 geographic context
    has_country = d["iso"].map(len) > 0
    context = rep["Climate zone"] | rep["Transferability and climate"]
    d["G4"] = (2 - has_country.astype(int) - context.astype(int)).astype(int)

    # G5 building integration
    coll = rep["Collection and storage systems"]
    dec = d["config"] == "Decentralised"
    d["G5"] = np.where(dec & coll, 0, np.where(dec | ((d["config"] == "Centralised") & coll), 1, 2))

    # G6 water-energy-environment nexus
    energy = rep["Electricity use (value, unit, period)"] | rep["Energy recovered"] | rep["Energy source and renewable share"]
    s6 = energy.astype(int) + d["cc_Emissions"].astype(int) + (pd.Series(d["has_recovery"], index=d.index) | rep["Water savings (m3/year)"]).astype(int)
    d["G6"] = s6.map(lambda k: _three(k, 2, 1))

    # G7 reporting
    s7 = sum(pd.Series(d[c], index=d.index).astype(int)
             for c in ["has_performance", "cc_Costs", "has_monitoring", "has_operation", "has_risk"])
    d["G7"] = s7.map(lambda k: _three(k, 4, 2))

    for g in GAPS:
        d[g] = d[g].astype(int)
    d["gap_total"] = d[GAPS].sum(axis=1)
    d["gap_open"] = [[GAP_LABEL[g] for g in GAPS if r[g] >= 1] or ["No gap"] for _, r in d[GAPS].iterrows()]
    d["gap_strong"] = [[GAP_LABEL[g] for g in GAPS if r[g] == 2] or ["No strong gap"] for _, r in d[GAPS].iterrows()]
    return d


# ----------------------------------------------------------------------------
# matrix
# ----------------------------------------------------------------------------
def _col_order(values, dim):
    vals = list(dict.fromkeys(values))
    ref = dp.SCHEME.get(dim, {}).get("items", [])
    known = [v for v in ref if v in vals]
    rest = [v for v in vals if v not in known and v not in EMPTY]
    tail = [v for v in vals if v in EMPTY]
    return known + rest + tail


EMPTY = {"Not reported", "None reported", "Not specified", "Not determined", "Not reported / n.a.",
         "Not applicable", "Multi-country / global", "Other / not specified"}


def gap_matrix(d, dim="application", top_examples=3):
    """Cells of the matrix: one dict per (gap, column value)."""
    e = d.explode(dim) if isinstance(d[dim].iloc[0], list) else d
    e = e[e[dim].notna() & (e[dim] != "")]
    counts = e[dim].value_counts()
    cols = _col_order(counts.index, dim)
    cols = [c for c in cols if counts[c] > 0]
    cells = []
    for ri, g in enumerate(GAPS):
        for ci, c in enumerate(cols):
            sub = e[e[dim] == c]
            sc = sub[g]
            strong = sub[sc == 2]
            ex = strong.sort_values("year", ascending=False)["title"].str.slice(0, 90).drop_duplicates().head(top_examples).tolist()
            cells.append(dict(r=ri, c=ci, n=int((sc >= 1).sum()), strong=int((sc == 2).sum()), base=int(len(sub)),
                              studies=int(sub.loc[sc >= 1, "study_id"].nunique()),
                              mean=round(float(sc.mean()), 3) if len(sub) else 0.0,
                              pct_strong=round(float((sc == 2).mean() * 100), 1) if len(sub) else 0.0,
                              examples=ex))
    row_n = [int((d[g] >= 1).sum()) for g in GAPS]
    return dict(rows=[GAP_LABEL[g] for g in GAPS], cols=cols, colN=[int(counts[c]) for c in cols], rowN=row_n,
                cells=cells, N=int(len(d)), studies=int(d["study_id"].nunique()))


def insight(m, dim):
    """One-sentence reading of the matrix."""
    cells = [c for c in m["cells"] if c["base"] >= 5 and m["cols"][c["c"]] not in EMPTY]
    if not cells:
        return "Too few cases in the current selection for a reliable reading."
    top_row = int(np.argmax(m["rowN"]))
    worst = max(cells, key=lambda c: c["mean"])
    best = min(cells, key=lambda c: c["mean"])
    return (f"The most frequent gap is <b>{m['rows'][top_row]}</b> ({m['rowN'][top_row]} of {m['N']} cases). "
            f"The strongest cell is <b>{m['rows'][worst['r']]} × {m['cols'][worst['c']]}</b> "
            f"(mean {worst['mean']:.2f}, {worst['strong']} of {worst['base']} cases with a strong gap); "
            f"the best covered is <b>{m['rows'][best['r']]} × {m['cols'][best['c']]}</b> (mean {best['mean']:.2f}). "
            f"Cells with fewer than 5 cases and 'not reported' columns are not considered here.")


# ----------------------------------------------------------------------------
# Plotly figure (returned as a plain dict, so no plotly import is needed;
# dcc.Graph accepts it directly)
# ----------------------------------------------------------------------------
FONT = "Inter, 'Segoe UI', Helvetica, Arial, sans-serif"
INK, INK2, GRID = "#1f2933", "#52606d", "#e6e9ed"


def fig_gap_map(d, dim="application", color_by="mean"):
    if d.empty:
        return {"data": [], "layout": {"height": 300, "xaxis": {"visible": False}, "yaxis": {"visible": False},
                                       "annotations": [{"text": "No cases match the current selection", "showarrow": False,
                                                        "x": 0.5, "y": 0.5, "xref": "paper", "yref": "paper"}]}}
    m = gap_matrix(d, dim)
    cols, rows, cells = m["cols"], m["rows"], m["cells"]
    xt = [f"{SHORT.get(c, c)}<br><span style='font-size:10px;color:#8a94a0'>n={n}</span>" for c, n in zip(cols, m["colN"])]
    yt = [f"{r}  <span style='font-size:10px;color:#8a94a0'>({n})</span>" for r, n in zip(rows, m["rowN"])]
    nmax = max([c["n"] for c in cells] + [1])
    pct = color_by == "pct"
    col_v = [c["pct_strong"] if pct else c["mean"] for c in cells]
    hover = []
    for c in cells:
        exs = "".join(f"<br>· {t}" for t in c["examples"])
        hover.append(f"<b>{rows[c['r']]}</b><br>{cols[c['c']]}<br>"
                     f"{c['n']} of {c['base']} cases with this gap ({c['studies']} studies)<br>"
                     f"strong gap: {c['strong']} · mean score {c['mean']:.2f}"
                     + (f"<br><i>Examples (strong gap):</i>{exs}" if exs else ""))
    trace = {
        "type": "scatter", "mode": "markers+text",
        "x": [xt[c["c"]] for c in cells], "y": [yt[c["r"]] for c in cells],
        "text": [str(c["n"]) if c["n"] else "" for c in cells], "textposition": "middle center",
        "textfont": {"size": 10, "color": ["#ffffff" if v > (60 if pct else 1.1) else INK for v in col_v]},
        "marker": {"size": [0 if c["n"] == 0 else 10 + 38 * np.sqrt(c["n"] / nmax) for c in cells],
                   "color": col_v, "cmin": 0, "cmax": 100 if pct else 2, "colorscale": SCALE,
                   "line": {"color": "white", "width": 1.5}, "opacity": 0.95,
                   "colorbar": {"title": {"text": "% of cases with a strong gap" if pct else
                                          "Mean gap score  (0 = absent · 1 = partial · 2 = strong)",
                                          "side": "top", "font": {"size": 11}},
                                "orientation": "h", "thickness": 10, "len": 0.45, "x": 0.5, "xanchor": "center",
                                "y": -0.04, "yanchor": "top",
                                "tickvals": [0, 25, 50, 75, 100] if pct else [0, 0.5, 1, 1.5, 2],
                                "ticksuffix": "%" if pct else ""}},
        "customdata": [[cols[c["c"]], c["r"]] for c in cells],
        "hovertext": hover, "hovertemplate": "%{hovertext}<extra></extra>",
    }
    layout = {
        "template": "plotly_white", "height": 64 * len(rows) + 230,
        "font": {"family": FONT, "size": 12, "color": INK},
        "margin": {"l": 10, "r": 20, "t": 10, "b": 90},
        "paper_bgcolor": "rgba(0,0,0,0)", "plot_bgcolor": "rgba(0,0,0,0)", "showlegend": False,
        "hoverlabel": {"bgcolor": "white", "bordercolor": GRID, "font": {"family": FONT, "size": 12, "color": INK}, "align": "left"},
        "xaxis": {"side": "top", "categoryorder": "array", "categoryarray": xt, "showgrid": True, "gridcolor": "#f1f3f5",
                  "zeroline": False, "tickfont": {"color": INK2}, "automargin": True, "fixedrange": True},
        "yaxis": {"categoryorder": "array", "categoryarray": yt, "autorange": "reversed", "showgrid": True,
                  "gridcolor": "#f1f3f5", "zeroline": False, "tickfont": {"color": INK2}, "automargin": True, "fixedrange": True},
    }
    return {"data": [trace], "layout": layout}


def gap_table(d, dim="application"):
    """Long table of the matrix (for the data table / download)."""
    m = gap_matrix(d, dim)
    return pd.DataFrame([{"Gap": m["rows"][c["r"]], COL_DIMS.get(dim, dim): m["cols"][c["c"]],
                          "Cases with gap": c["n"], "Strong gap": c["strong"], "Cases in column": c["base"],
                          "Studies with gap": c["studies"], "Mean score": c["mean"], "% strong": c["pct_strong"]}
                         for c in m["cells"]])


# ----------------------------------------------------------------------------
# stand-alone HTML page
# ----------------------------------------------------------------------------
VIEWS = [("application", "Gaps × reuse application",
          "Which reuse applications (d) leave each research gap open? A case with several applications counts in each."),
         ("region", "Gaps × region", "Where the gaps sit geographically. Multi-country reviews are grouped as Global / multi."),
         ("treatment", "Gaps × treatment barrier", "Engineered, nature-based and combined treatment trains (b)."),
         ("config", "Gaps × system configuration", "Centralised versus decentralised systems.")]


def export_html(d, out=HERE / "gap_map.html", template=HERE / "gap_map_template.html"):
    payload = {"N": int(len(d)), "studies": int(d["study_id"].nunique()),
               "defs": [{"g": g, "label": GAP_DEFS[g][0], "rule": GAP_DEFS[g][1]} for g in GAPS],
               "views": []}
    for dim, title, sub in VIEWS:
        m = gap_matrix(d, dim)
        m["cols_short"] = [SHORT.get(c, c) for c in m["cols"]]
        payload["views"].append(dict(key=dim, title=title, sub=sub, insight=insight(m, dim), **m))
    html = Path(template).read_text(encoding="utf-8").replace("/*__DATA__*/null", json.dumps(payload, ensure_ascii=False))
    Path(out).write_text(html, encoding="utf-8")
    return out


if __name__ == "__main__":
    data, _ = dp.load()
    data = add_gap_codes(data)
    cols = ["case_id", "study_id", "title", "config", "region"] + GAPS + ["gap_total"]
    data[cols].to_csv(HERE / "gap_codes.csv", index=False)
    print("gap_codes.csv written")
    print(data[GAPS].apply(lambda s: s.value_counts()).fillna(0).astype(int).to_string())
    print("written:", export_html(data))
