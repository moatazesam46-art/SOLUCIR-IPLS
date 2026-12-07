"""SOLUCIR dashboard - figure builders (pure functions: data in, plotly figure out)."""
import re

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from data_prep import SCHEME, DIMENSIONS

# ----------------------------------------------------------------------------
# style
# ----------------------------------------------------------------------------
INK, INK2, MUTED, GRID = "#1f2933", "#52606d", "#8a94a0", "#e6e9ed"
FONT = "Inter, 'Segoe UI', Helvetica, Arial, sans-serif"
# SOLUCIR palette (teal / blue / purple bar-chart infographics)
TEAL, CYAN, BLUE, PURPLE, VIOLET, MAGENTA, LILAC = "#13B5A7", "#21A0C3", "#4479BF", "#7A5DC7", "#7B2FBF", "#C651BF", "#C27CF2"
LIGHT = "#D9DCE1"   # empty / not reported
PALETTE = [TEAL, CYAN, BLUE, PURPLE, VIOLET, MAGENTA, LILAC, "#6FD3C9", "#8FB3E3", "#B9A6E8"]
STAGE_COLOR = {  # colours of the conceptual scheme boxes
    "config": BLUE, "source": TEAL, "treatment": PURPLE,
    "digital": MAGENTA, "application": CYAN, "crosscut": "#6b7280", "strand": VIOLET, "system_type": TEAL,
}
CONFIG_COLOR = {"Centralised": BLUE, "Decentralised": TEAL, "Not determined": "#B8BEC6"}
STRAND_COLOR = {"Water reuse": TEAL, "Wastewater treatment": BLUE, "Drinking water supply": PURPLE}
BLUES = ["#f2fbfa", "#d3f0ec", "#a6e1d9", "#6dcdc2", "#21A0C3", "#4479BF", "#5a4fb0", "#3f2f86"]  # sequential teal->purple
TRL_CLASS_COLOR = {"Research (TRL 1-3)": LILAC, "Development (TRL 4-6)": CYAN,
                   "Deployment (TRL 7-9)": TEAL, "Not applicable": LIGHT}
EMPTY_LABELS = {"Not reported", "None reported", "Not specified", "Not determined", "No gap stated",
                "Not reported / n.a.", "Not applicable", "Multi-country / global", "Other / not specified"}


def base(fig, height=360, title=None, legend=True, margin=None):
    fig.update_layout(
        template="plotly_white", height=height, font=dict(family=FONT, size=12, color=INK),
        title=dict(text=title, x=0, xanchor="left", font=dict(size=14, color=INK)) if title else None,
        margin=margin or dict(l=10, r=10, t=44 if title else 16, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1, font=dict(size=11, color=INK2)),
        hoverlabel=dict(bgcolor="white", font=dict(family=FONT, size=12, color=INK), bordercolor=GRID),
        bargap=0.28,
    )
    fig.update_xaxes(gridcolor=GRID, linecolor=GRID, zeroline=False, tickfont=dict(color=INK2), title_font=dict(color=INK2, size=12))
    fig.update_yaxes(gridcolor=GRID, linecolor=GRID, zeroline=False, tickfont=dict(color=INK2), title_font=dict(color=INK2, size=12))
    return fig


def empty(msg="No cases match the current selection", height=300):
    fig = go.Figure()
    fig.add_annotation(text=msg, x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False, font=dict(color=MUTED, size=13))
    fig.update_xaxes(visible=False); fig.update_yaxes(visible=False)
    return base(fig, height=height, legend=False)


def explode(d, col):
    return d[["case_id", col]].explode(col) if isinstance(d[col].iloc[0], list) else d[["case_id", col]]


def counts(d, col, drop_empty=False):
    e = explode(d, col)
    c = e.groupby(col)["case_id"].nunique().sort_values(ascending=False)
    if drop_empty:
        c = c[~c.index.isin(EMPTY_LABELS)]
    return c


# ----------------------------------------------------------------------------
# filters
# ----------------------------------------------------------------------------
def apply_filters(d, filters):
    """filters = {column: [values]} ; OR within a column, AND across columns."""
    if not filters:
        return d
    m = pd.Series(True, index=d.index)
    for col, vals in filters.items():
        if not vals or col not in d:
            continue
        vals = set(vals)
        if col == "crosscut":  # cross-cutting = case reports ALL selected factors
            for v in vals:
                m &= d["cc_" + v]
        elif isinstance(d[col].iloc[0], list):
            m &= d[col].map(lambda lst: bool(vals.intersection(lst)))
        elif col == "iso":
            m &= d["iso"].map(lambda lst: bool(vals.intersection(lst)))
        else:
            m &= d[col].isin(vals)
    return d[m]


# ----------------------------------------------------------------------------
# summary plots
# ----------------------------------------------------------------------------
def hbar(c, title, color=TEAL, height=None, total=None, xtitle="Cases"):
    c = c.iloc[::-1]
    pct = (c / total * 100).round(0) if total else None
    fig = go.Figure(go.Bar(
        x=c.values, y=c.index, orientation="h", marker=dict(color=color, cornerradius=4),
        text=[f"{v}" for v in c.values], textposition="outside", cliponaxis=False,
        textfont=dict(color=INK2, size=11),
        customdata=pct.values if pct is not None else None,
        hovertemplate="%{y}<br><b>%{x}</b> cases" + (" (%{customdata:.0f}%)" if pct is not None else "") + "<extra></extra>"))
    fig.update_xaxes(title=xtitle, showgrid=True)
    fig.update_yaxes(showgrid=False, automargin=True)
    return base(fig, height=height or max(220, 34 * len(c) + 70), title=title, legend=False)


def fig_years(d):
    st = d.drop_duplicates("study_id")
    c = st["year"].dropna().astype(int).value_counts().sort_index()
    fig = go.Figure(go.Bar(x=c.index.astype(str), y=c.values, marker=dict(color=TEAL, cornerradius=4),
                           hovertemplate="%{x}: <b>%{y}</b> studies<extra></extra>"))
    fig.update_yaxes(title="Studies"); fig.update_xaxes(type="category", showgrid=False)
    return base(fig, 300, "Studies by publication year", legend=False)


def fig_study_type(d):
    return hbar(d.drop_duplicates("study_id")["study_type"].value_counts(), "Studies by type", xtitle="Studies")


def fig_scheme_counts(d, col):
    color = STAGE_COLOR.get(col, TEAL)
    titles = {"source": "a · Water sources", "treatment": "b · Treatment barriers", "digital": "c · Digital support",
              "application": "d · Applications / end uses", "scale": "Implementation scale", "region": "Region",
              "strand": "Literature strand", "system_type": "Decentralised system type",
              "config": "System configuration", "crosscut": "Cross-cutting factors reported"}
    return hbar(counts(d, col), titles.get(col, col), color=color, total=len(d))


def fig_countries(d, top=15):
    e = d[["case_id", "iso", "country"]].copy()
    e = e[e["iso"].map(len) > 0].explode("iso")
    from data_prep import ISO_NAME
    names = e.groupby("iso")["country"].first()
    c = e.groupby("iso")["case_id"].nunique().sort_values(ascending=False).head(top)
    c.index = [ISO_NAME.get(i, names[i].split(";")[0]) for i in c.index]
    return hbar(c, f"Top {top} countries (cases)", color=TEAL)


def fig_trl_dist(d):
    t = d["trl"].dropna().astype(int)
    c = t.value_counts().reindex(range(1, 10), fill_value=0)
    cls = ["Research (TRL 1-3)"] * 3 + ["Development (TRL 4-6)"] * 3 + ["Deployment (TRL 7-9)"] * 3
    fig = go.Figure()
    for k in ["Research (TRL 1-3)", "Development (TRL 4-6)", "Deployment (TRL 7-9)"]:
        idx = [i for i in range(9) if cls[i] == k]
        fig.add_bar(x=[f"TRL {i+1}" for i in idx], y=[c.iloc[i] for i in idx], name=k,
                    marker=dict(color=TRL_CLASS_COLOR[k], cornerradius=4),
                    hovertemplate="%{x}: <b>%{y}</b> cases<extra>" + k + "</extra>")
    fig.update_yaxes(title="Cases"); fig.update_xaxes(showgrid=False)
    na = int(d["trl"].isna().sum())
    return base(fig, 320, f"TRL distribution ({na} cases not applicable / not classifiable)")


def fig_removal(par, d):
    p = par[par["case_id"].isin(d["case_id"])].dropna(subset=["removal"])
    if p.empty:
        return empty("No removal efficiencies reported for this selection")
    g = p.groupby("par_category")["removal"].agg(["mean", "std", "count"]).sort_values("mean")
    fig = go.Figure(go.Bar(
        x=g["mean"], y=g.index, orientation="h", marker=dict(color=CYAN, cornerradius=4),
        text=[f"{m:.0f}%  (n={n})" for m, n in zip(g["mean"], g["count"])], textposition="outside", cliponaxis=False,
        textfont=dict(color=INK2, size=11),
        customdata=g["std"].fillna(0),
        hovertemplate="%{y}<br>mean removal <b>%{x:.1f}%</b> ± %{customdata:.1f} (SD)<extra></extra>"))
    fig.update_xaxes(title="Mean removal (%)", range=[0, 125], tickvals=[0, 25, 50, 75, 100])
    fig.update_yaxes(showgrid=False, automargin=True)
    return base(fig, max(260, 36 * len(g) + 80), "Mean removal by parameter class", legend=False)


# ----------------------------------------------------------------------------
# Sankey - flows along the conceptual scheme
# ----------------------------------------------------------------------------
STAGE_LABEL = {"strand": "Strand", "system_type": "System type", "config": "Configuration", "source": "a · Source", "source_detail": "a · Water type",
               "treatment": "b · Treatment", "families": "b · Technology", "digital": "c · Digital",
               "application": "d · Application", "trl_class": "TRL class", "scale": "Scale"}


def hex_rgba(h, a):
    h = h.lstrip("#"); return f"rgba({int(h[0:2],16)},{int(h[2:4],16)},{int(h[4:6],16)},{a})"


def fig_sankey(d, stages=("source", "treatment", "digital", "application"), hide_empty=False, height=560):
    if d.empty:
        return empty()
    stages = list(stages)
    nodes, idx, ncolor = [], {}, []
    flows = {}
    for _, r in d.iterrows():
        vals = []
        for st in stages:
            v = r[st] if isinstance(r[st], list) else [r[st]]
            if hide_empty:
                v = [x for x in v if x not in EMPTY_LABELS] or ["(not reported)"]
            vals.append(v)
        # each case carries a total weight of 1, split evenly over its label combinations
        for k in range(len(stages) - 1):
            w = 1.0 / (len(vals[k]) * len(vals[k + 1]))
            for a in vals[k]:
                for b in vals[k + 1]:
                    key = ((k, a), (k + 1, b))
                    flows[key] = flows.get(key, 0) + w
    # node list ordered by scheme order
    for k, st in enumerate(stages):
        order = SCHEME.get(st, {}).get("items", [])
        present = sorted({a for (ka, a), _ in flows if ka == k} | {b for _, (kb, b) in flows if kb == k},
                         key=lambda x: (order.index(x) if x in order else 99, x))
        for v in present:
            idx[(k, v)] = len(nodes)
            nodes.append(v)
            col = CONFIG_COLOR.get(v) if st == "config" else STRAND_COLOR.get(v, VIOLET) if st == "strand" else STAGE_COLOR.get(st if st in STAGE_COLOR else
                                                                             {"source_detail": "source", "families": "treatment"}.get(st, "config"))
            ncolor.append(LIGHT if v in EMPTY_LABELS or v == "(not reported)" else col)
    src, tgt, val, lcol = [], [], [], []
    for ((ka, a), (kb, b)), v in flows.items():
        src.append(idx[(ka, a)]); tgt.append(idx[(kb, b)]); val.append(round(v, 3))
        lcol.append(hex_rgba(ncolor[idx[(ka, a)]], 0.28))
    fig = go.Figure(go.Sankey(
        arrangement="snap",
        node=dict(label=nodes, color=ncolor, pad=14, thickness=16, line=dict(color="white", width=1),
                  hovertemplate="%{label}<br><b>%{value:.0f}</b> cases<extra></extra>"),
        link=dict(source=src, target=tgt, value=val, color=lcol,
                  hovertemplate="%{source.label} → %{target.label}<br><b>%{value:.1f}</b> case-weighted<extra></extra>"),
    ))
    for k, st in enumerate(stages):
        fig.add_annotation(x=k / (len(stages) - 1), y=1.06, xref="paper", yref="paper", showarrow=False,
                           text=f"<b>{STAGE_LABEL.get(st, st)}</b>", font=dict(size=12, color=STAGE_COLOR.get(st, INK2)),
                           xanchor="center" if 0 < k < len(stages) - 1 else ("left" if k == 0 else "right"))
    return base(fig, height, None, legend=False, margin=dict(l=10, r=10, t=40, b=10))


# ----------------------------------------------------------------------------
# Heatmap - relationships between two dimensions
# ----------------------------------------------------------------------------
def cross(d, rdim, cdim):
    a = explode(d, rdim).rename(columns={rdim: "r"})
    b = explode(d, cdim).rename(columns={cdim: "c"})
    m = a.merge(b, on="case_id")
    return m.groupby(["r", "c"])["case_id"].nunique().unstack(fill_value=0)


def order_items(labels, dim):
    order = SCHEME.get(dim, {}).get("items", [])
    extra = {"trl_class": ["Research (TRL 1-3)", "Development (TRL 4-6)", "Deployment (TRL 7-9)"],
             "config": ["Centralised", "Decentralised"],
             "scale": ["Household", "Building", "Neighbourhood / cluster", "Community / district",
                       "Industrial / commercial site", "Regional / national", "Pilot"]}.get(dim, order)
    return sorted(labels, key=lambda x: (x in EMPTY_LABELS, extra.index(x) if x in extra else 50, x))


def fig_heatmap(d, rdim="source", cdim="application", norm="count", hide_empty=True, height=None):
    if d.empty:
        return empty()
    t = cross(d, rdim, cdim)
    if hide_empty:
        t = t.loc[[i for i in t.index if i not in EMPTY_LABELS], [c for c in t.columns if c not in EMPTY_LABELS]]
    if t.empty:
        return empty("Nothing to show for this combination")
    t = t.loc[order_items(t.index, rdim), order_items(t.columns, cdim)]
    if rdim == "families":
        t = t.loc[t.sum(axis=1).sort_values(ascending=False).index]
    z = t.values.astype(float)
    if norm == "row":
        rs = explode(d, rdim).groupby(rdim)["case_id"].nunique().reindex(t.index).values[:, None]
        z = np.where(rs > 0, z / rs * 100, 0)
    text = [[(f"{v:.0f}%" if norm == "row" else f"{int(v)}") if v else "" for v in row] for row in z]
    fig = go.Figure(go.Heatmap(
        z=z, x=list(t.columns), y=list(t.index), text=text, texttemplate="%{text}",
        textfont=dict(size=11), colorscale=[[i / (len(BLUES) - 1), c] for i, c in enumerate(BLUES)],
        xgap=2, ygap=2, customdata=t.values,
        colorbar=dict(title=dict(text="% of row" if norm == "row" else "Cases", font=dict(size=11)), thickness=10, len=0.8),
        hovertemplate="%{y} × %{x}<br><b>%{customdata}</b> cases" + (" (%{z:.0f}% of row)" if norm == "row" else "") + "<extra></extra>",
    ))
    fig.update_xaxes(side="top", tickangle=-30 if len(t.columns) > 4 else 0, showgrid=False, title=DIMENSIONS[cdim][0])
    fig.update_yaxes(autorange="reversed", showgrid=False, automargin=True, title=DIMENSIONS[rdim][0])
    return base(fig, height or max(320, 30 * len(t.index) + 190), None, legend=False, margin=dict(l=10, r=10, t=10, b=10))


def fig_removal_heatmap(par, d, rdim="treatment"):
    p = par[par["case_id"].isin(d["case_id"])].dropna(subset=["removal"])
    if p.empty:
        return empty("No removal efficiencies reported for this selection")
    e = explode(d, rdim).rename(columns={rdim: "r"})
    m = p.merge(e, on="case_id")
    m = m[~m["r"].isin(EMPTY_LABELS)]
    g = m.groupby(["r", "par_category"])["removal"].agg(["mean", "count"]).reset_index()
    z = g.pivot(index="r", columns="par_category", values="mean")
    n = g.pivot(index="r", columns="par_category", values="count").reindex_like(z)
    z = z.loc[order_items(z.index, rdim)]; n = n.loc[z.index]
    text = [[f"{v:.0f}%<br>n={int(k)}" if not np.isnan(v) else "" for v, k in zip(r1, r2)]
            for r1, r2 in zip(z.values, n.fillna(0).values)]
    greens = ["#f2fbfa", "#c9eee9", "#93dcd3", "#13B5A7", "#21A0C3", "#4479BF", "#3f2f86"]
    fig = go.Figure(go.Heatmap(
        z=z.values, x=list(z.columns), y=list(z.index), text=text, texttemplate="%{text}", zmin=0, zmax=100,
        colorscale=[[i / 6, c] for i, c in enumerate(greens)], xgap=2, ygap=2, customdata=n.fillna(0).values,
        colorbar=dict(title=dict(text="Mean<br>removal %", font=dict(size=11)), thickness=10, len=0.8),
        hovertemplate="%{y} · %{x}<br>mean removal <b>%{z:.1f}%</b> (n=%{customdata})<extra></extra>"))
    fig.update_xaxes(side="top", tickangle=-30, showgrid=False)
    fig.update_yaxes(autorange="reversed", showgrid=False, automargin=True)
    return base(fig, max(300, 34 * len(z.index) + 190), None, legend=False, margin=dict(l=10, r=10, t=10, b=10))


# ----------------------------------------------------------------------------
# Bubble charts - research gaps
# ----------------------------------------------------------------------------
EVIDENCE_DIMS = [
    ("Treatment performance", "has_performance"), ("Digital monitoring / control", "has_monitoring"),
    ("Operation & reliability", "has_operation"), ("Risk assessment", "has_risk"), ("Resource recovery (beyond water)", "has_recovery"),
    ("Costs", "cc_Costs"), ("Emissions / energy", "cc_Emissions"), ("Legislation", "cc_Legislation"),
    ("Social acceptance", "cc_Social acceptance"),
]


def _groups(d, by):
    """rows of the bubble chart: list of (group label, row label, mask)."""
    rows = []
    for dim in by:
        items = SCHEME[dim]["items"] if dim in SCHEME else sorted(set(explode(d, dim)[dim]) - EMPTY_LABELS)
        for it in items:
            col = d[dim]
            mask = col.map(lambda v: it in v) if isinstance(col.iloc[0], list) else (col == it)
            if mask.sum():
                rows.append((dim, it, mask))
    return rows


def fig_evidence_gaps(d, by=("config", "source", "treatment", "application")):
    if d.empty:
        return empty()
    rows = _groups(d, by)
    xs, ys, size, share, n_tot, colors = [], [], [], [], [], []
    ylabels = []
    for dim, it, mask in rows:
        sub = d[mask]
        ylabels.append(it)
        for lab, col in EVIDENCE_DIMS:
            k = int(sub[col].sum())
            xs.append(lab); ys.append(it); size.append(k); share.append(k / len(sub) * 100); n_tot.append(len(sub))
    share = np.array(share)
    smax = max(size) if size else 1
    fig = go.Figure(go.Scatter(
        x=xs, y=ys, mode="markers",
        marker=dict(size=[6 + 34 * np.sqrt(s / smax) for s in size], color=share, cmin=0, cmax=100,
                    colorscale=[[0, MAGENTA], [0.5, "#f4f1f8"], [1, TEAL]],
                    line=dict(color="white", width=2), opacity=0.92,
                    colorbar=dict(title=dict(text="% of cases reporting  (magenta = evidence gap)", font=dict(size=11), side="top"),
                                  orientation="h", thickness=10, len=0.5, x=0.5, xanchor="center", y=-0.02, yanchor="top",
                                  tickvals=[0, 25, 50, 75, 100], ticksuffix="%")),
        customdata=np.stack([size, n_tot, share], axis=1),
        hovertemplate="<b>%{y}</b> · %{x}<br>%{customdata[0]:.0f} of %{customdata[1]:.0f} cases report it "
                      "(%{customdata[2]:.0f}%)<extra></extra>"))
    # group separators / labels
    seen, pos = [], 0
    for dim, it, _ in rows:
        if dim not in seen:
            seen.append(dim)
            fig.add_hline(y=pos - 0.5, line=dict(color=GRID, width=1)) if pos else None
            fig.add_annotation(x=1.01, xref="paper", y=pos - 0.4, yref="y", text="<b>" + SCHEME.get(dim, {}).get("label", DIMENSIONS.get(dim, (dim,))[0]) + "</b>",
                               showarrow=False, xanchor="left", yanchor="top", font=dict(size=11, color=STAGE_COLOR.get(dim, MUTED)))
        pos += 1
    fig.update_yaxes(categoryorder="array", categoryarray=ylabels, autorange="reversed", showgrid=False, automargin=True)
    fig.update_xaxes(side="top", tickangle=-25, showgrid=True, gridcolor="#f1f3f5")
    return base(fig, 46 * len(rows) + 210, None, legend=False, margin=dict(l=10, r=170, t=10, b=70))


def fig_stated_gaps(d, by="config"):
    if d.empty:
        return empty()
    e = d[["case_id", "gaps", by]].explode("gaps")
    if isinstance(d[by].iloc[0], list):
        e = e.explode(by)
    e = e[(e["gaps"] != "No gap stated") & (~e[by].isin(EMPTY_LABELS))]
    if e.empty:
        return empty("No stated gaps for this selection")
    g = e.groupby([by, "gaps"])["case_id"].nunique().reset_index(name="n")
    tot = d[[ "case_id", by]].explode(by) if isinstance(d[by].iloc[0], list) else d[["case_id", by]]
    tot = tot.groupby(by)["case_id"].nunique()
    g["share"] = g.apply(lambda r: r["n"] / tot[r[by]] * 100, axis=1)
    themes = e.groupby("gaps")["case_id"].nunique().sort_values(ascending=False).index.tolist()
    groups = order_items(g[by].unique(), by)
    smax = g["n"].max()
    fig = go.Figure()
    for grp in groups:
        sub = g[g[by] == grp]
        col = CONFIG_COLOR.get(grp, STRAND_COLOR.get(grp, STAGE_COLOR.get(by, TEAL)))
        fig.add_scatter(
            x=sub["gaps"], y=[grp] * len(sub), mode="markers+text", name=grp,
            marker=dict(size=8 + 46 * np.sqrt(sub["n"] / smax), color=col, opacity=0.8, line=dict(color="white", width=2)),
            text=[f"{s:.0f}%" for s in sub["share"]], textfont=dict(size=10, color=INK), textposition="middle center",
            customdata=np.stack([sub["n"], sub["share"]], axis=1),
            hovertemplate="<b>%{y}</b> · %{x}<br>stated in %{customdata[0]} cases (%{customdata[1]:.0f}% of group)<extra></extra>")
    fig.update_xaxes(categoryorder="array", categoryarray=themes, tickangle=-25, side="top", showgrid=True, gridcolor="#f1f3f5")
    fig.update_yaxes(categoryorder="array", categoryarray=groups, autorange="reversed", showgrid=False, automargin=True)
    return base(fig, 70 * len(groups) + 200, None, legend=False, margin=dict(l=10, r=10, t=10, b=10))


# ----------------------------------------------------------------------------
# Map
# ----------------------------------------------------------------------------
def fig_map(d, height=520, color_by="config"):
    from data_prep import ISO_NAME
    e = d[["case_id", "study_id", "iso", "country", "config"]].copy()
    e = e[e["iso"].map(len) > 0].explode("iso")
    if e.empty:
        return empty("No geolocated cases in this selection")
    g = e.groupby("iso").agg(cases=("case_id", "nunique"), studies=("study_id", "nunique"),
                             dec=("config", lambda x: (x == "Decentralised").sum()),
                             cen=("config", lambda x: (x == "Centralised").sum()),
                             name=("country", "first")).reset_index()
    g["label"] = [ISO_NAME.get(i, n.split(";")[0]) for i, n in zip(g["iso"], g["name"])]
    fig = go.Figure(go.Choropleth(
        locations=g["iso"], z=g["cases"], text=g["label"],
        colorscale=[[i / (len(BLUES) - 2), c] for i, c in enumerate(BLUES[1:])], marker_line_color="white", marker_line_width=0.5,
        customdata=np.stack([g["studies"], g["dec"], g["cen"]], axis=1),
        showlegend=False,
        colorbar=dict(title=dict(text="Literature<br>cases per<br>country", font=dict(size=10)), thickness=10, len=0.6),
        hovertemplate="<b>%{text}</b><br>%{z} cases · %{customdata[0]} studies<br>"
                      "decentralised %{customdata[1]} · centralised %{customdata[2]}<extra></extra>"))
    pts = d.dropna(subset=["lat", "lon"])
    if len(pts):
        palette, col_ = (STRAND_COLOR, "strand") if color_by == "strand" else (CONFIG_COLOR, "config")
        for cfg, col in palette.items():
            sp = pts[pts[col_] == cfg]
            if len(sp):
                fig.add_scattergeo(lat=sp["lat"], lon=sp["lon"], mode="markers", name=f"{cfg} ({len(sp)})",
                                   marker=dict(size=8, color=col, line=dict(color="white", width=1.5)),
                                   text=sp["case_id"] + " · " + sp["city"].str[:40],
                                   hovertemplate="%{text}<extra></extra>")
    _legend_item(fig, "No literature case", "#eef0f2", line=dict(color="#c4c9cf", width=1))
    fig.update_geos(showframe=False, showcoastlines=False, showcountries=True, countrycolor="#ffffff",
                    showland=True, landcolor="#eef0f2", projection_type="natural earth", bgcolor="rgba(0,0,0,0)")
    fig = base(fig, height, None, legend=True, margin=dict(l=0, r=0, t=0, b=0))
    fig.update_layout(legend=dict(orientation="h", yanchor="top", y=0.0, xanchor="left", x=0, font=dict(size=10, color=INK2),
                                  title=dict(text="Plants (colour = " + ("literature strand" if color_by == "strand" else "configuration")
                                             + "):  ", font=dict(size=10))))
    return fig



# ----------------------------------------------------------------------------
# Plant maps: decentralised plants  x  water reuse (literature)
# ----------------------------------------------------------------------------
PLANT_PALETTE = {          # one colour per layer, used by the maps, the table and the legend
    "all": "#b8bec6",      # every geolocated treatment plant (grey, background)
    "dec": TEAL,           # decentralised plants (same teal as CONFIG_COLOR)
    "reuse": BLUE,         # plants that implement water reuse (blue rings)
    "both": PURPLE,     # decentralised AND reuse = the overlay (purple, as 'Treatment barriers')
}
LOC_LABEL = {"site": "Named site / city", "area": "Area / multi-site", "laboratory": "Laboratory",
             "hypothetical": "Hypothetical / modelled"}
REUSE_STATUS = ["Operational", "Pilot / demonstration", "Under construction", "Planned", "Not reported / n.a."]


def plant_layers(d, loc_types=None, reuse_status=None, config=("Decentralised",)):
    """Split the geolocated cases into the layers used by the plant maps.

    returns dict(all=..., dec=..., reuse=..., both=...) of DataFrames.
    all   = every geolocated case (centralised, decentralised, not determined)
    dec   = decentralised cases
    reuse = cases that implement water reuse with the chosen status
    both  = dec AND reuse (the overlay)"""
    g = d.dropna(subset=["lat", "lon"]).copy()
    if loc_types is not None:
        g = g[g["loc_type"].isin(loc_types)]
    dec = g[g["config"].isin(config)]
    reuse = g[g["reuse"]]
    if reuse_status is not None:
        reuse = reuse[reuse["status"].isin(reuse_status)]
    both = dec[dec["case_id"].isin(reuse["case_id"])].copy()
    # several cases of one study can describe the same site and the same population: count the people once
    dup = both.duplicated(["study_id", "city", "people_raw"], keep="first") & both["people"].notna()
    both.loc[dup, "people"] = np.nan
    return {"all": g, "dec": dec, "reuse": reuse, "both": both}


def people_total(df):
    p = df["people"].dropna()
    return float(p.sum()), int(len(p))


def _hover(df):
    pe = df["people"].map(lambda v: "not reported" if pd.isna(v) else f"{v:,.0f}")
    return (df["case_id"] + " · " + df["city"].str[:48] + "<br>" + df["country"] +
            "<br>" + df["config"] + " · " + df["status"] + "<br>people served / PE: " + pe +
            "<br>reuse: " + df["reuse"].map({True: "yes", False: "no / not reported"}) +
            "<br>location: " + df["loc_type"].map(LOC_LABEL).fillna("") + "<extra></extra>")


def fig_plant_map(d, layers=("dec",), loc_types=None, reuse_status=None, include_nd=False, view="world", height=560):
    """World (or Europe) map of plants.

    layers: any of 'all' (every plant, grey), 'dec' (decentralised, teal), 'reuse' (water reuse, blue ring).
    When 'dec' and 'reuse' are both on, the overlap is drawn as a purple filled dot."""
    cfg = ("Decentralised", "Not determined") if include_nd else ("Decentralised",)
    L = plant_layers(d, loc_types, reuse_status, cfg)
    fig = go.Figure()
    layers = set(layers or [])
    if "all" in layers and len(L["all"]):
        a = L["all"]
        fig.add_scattergeo(lat=a["lat"], lon=a["lon"], mode="markers", name=f"All treatment plants ({len(a)})",
                           marker=dict(size=6, color=PLANT_PALETTE["all"], line=dict(color="white", width=0.8)),
                           customdata=a["case_id"], hovertemplate=_hover(a), text=None, opacity=0.9)
    both_on = {"dec", "reuse"} <= layers
    if "dec" in layers and len(L["dec"]):
        x = L["dec"]
        if both_on:
            x = x[~x["case_id"].isin(L["both"]["case_id"])]
        fig.add_scattergeo(lat=x["lat"], lon=x["lon"], mode="markers", name=f"Decentralised plants ({len(L['dec'])})",
                           marker=dict(size=9, color=PLANT_PALETTE["dec"], line=dict(color="white", width=1.2)),
                           customdata=x["case_id"], hovertemplate=_hover(x))
    if "reuse" in layers and len(L["reuse"]):
        x = L["reuse"]
        if both_on:
            x = x[~x["case_id"].isin(L["both"]["case_id"])]
        fig.add_scattergeo(lat=x["lat"], lon=x["lon"], mode="markers", name=f"Water reuse plants ({len(L['reuse'])})",
                           marker=dict(size=9, color="rgba(255,255,255,0.0)", line=dict(color=PLANT_PALETTE["reuse"], width=2.4)),
                           customdata=x["case_id"], hovertemplate=_hover(x))
    if both_on and len(L["both"]):
        b = L["both"]
        fig.add_scattergeo(lat=b["lat"], lon=b["lon"], mode="markers",
                           name=f"Decentralised + water reuse ({len(b)})",
                           marker=dict(size=11, color=PLANT_PALETTE["both"], line=dict(color="white", width=1.5)),
                           customdata=b["case_id"], hovertemplate=_hover(b))
    if not fig.data:
        return empty("Switch on a layer (and check the location types) to see plants", height=height)
    geo = dict(showframe=False, showcoastlines=True, coastlinecolor="#d5dae0", showcountries=True, countrycolor="#ffffff",
               showland=True, landcolor="#eef0f2", showocean=True, oceancolor="#f7fafd", bgcolor="rgba(0,0,0,0)")
    if view == "europe":
        geo.update(projection_type="mercator", lataxis_range=[34, 62], lonaxis_range=[-12, 34], resolution=50)
    else:
        geo.update(projection_type="natural earth")
    fig.update_geos(**geo)
    fig = base(fig, height, None, legend=True, margin=dict(l=0, r=0, t=0, b=0))
    fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=0.0, xanchor="left", x=0.0,
                                  bgcolor="rgba(255,255,255,0.85)", title=dict(text="Plant layers:  ", font=dict(size=10)),
                                  font=dict(size=10, color=INK2)), clickmode="event+select")
    return fig


def overlay_summary(d, loc_types=None, reuse_status=None, include_nd=False):
    """Numbers for the overlay: decentralised plants that implement water reuse, people served, European regions."""
    cfg = ("Decentralised", "Not determined") if include_nd else ("Decentralised",)
    L = plant_layers(d, loc_types, reuse_status, cfg)
    both = L["both"]
    tot, n_known = people_total(both)
    eu = both[both["region"] == "Europe"]
    eu_tot, eu_known = people_total(eu)
    reg = (eu.groupby("eu_region", dropna=False)
             .agg(plants=("case_id", "nunique"), studies=("study_id", "nunique"), country=("country", "first"),
                  people=("people", "sum"), with_people=("people", lambda x: int(x.notna().sum())))
             .reset_index().rename(columns={"eu_region": "region"}))
    reg["region"] = reg["region"].replace("", "Not located (region unknown)")
    reg = reg.sort_values(["plants", "people"], ascending=False).reset_index(drop=True)
    return {"n_all": len(L["all"]), "n_dec": len(L["dec"]), "n_reuse": len(L["reuse"]), "n_both": len(both),
            "people": tot, "people_n": n_known, "eu_n": len(eu), "eu_people": eu_tot, "eu_people_n": eu_known,
            "eu_regions": reg, "countries": both["country"].nunique(), "both": both}

# ----------------------------------------------------------------------------
# TRL views
# ----------------------------------------------------------------------------
def fig_trl_by(d, by="config"):
    t = d.dropna(subset=["trl"])
    if t.empty:
        return empty()
    e = t[["case_id", "trl", by]].explode(by) if isinstance(t[by].iloc[0], list) else t[["case_id", "trl", by]]
    e = e[~e[by].isin(EMPTY_LABELS)]
    groups = order_items(e[by].unique(), by)
    fig = go.Figure()
    pal = PALETTE
    for k, grp in enumerate(groups):
        sub = e[e[by] == grp]
        c = sub["trl"].astype(int).value_counts().reindex(range(1, 10), fill_value=0)
        col = CONFIG_COLOR.get(grp, STRAND_COLOR.get(grp, pal[k % len(pal)]))
        fig.add_bar(x=[f"TRL {i}" for i in range(1, 10)], y=(c / len(sub) * 100).values, name=f"{grp} (n={len(sub)})",
                    marker=dict(color=col, cornerradius=3), customdata=c.values,
                    hovertemplate="%{x}: <b>%{y:.0f}%</b> (%{customdata} cases)<extra>" + grp + "</extra>")
    fig.update_yaxes(title="% of cases in group", ticksuffix="%")
    fig.update_xaxes(showgrid=False)
    fig.update_layout(barmode="group", bargroupgap=0.08)
    return base(fig, 360, None)


def fig_trl_families(d):
    t = d.dropna(subset=["trl"])
    t = t[t["trl_source"] != "Derived from component maturity"]
    e = t[["case_id", "trl", "families", "config"]].explode("families")
    e = e[e["families"] != "Not specified"]
    if e.empty:
        return empty()
    g = e.groupby("families")["trl"].agg(["mean", "count", "min", "max"])
    g = g[g["count"] >= 2].sort_values("mean")
    fig = go.Figure()
    fig.add_scatter(x=g["min"], y=g.index, mode="markers", marker=dict(size=0), showlegend=False, hoverinfo="skip")
    for fam, r in g.iterrows():
        fig.add_shape(type="line", x0=r["min"], x1=r["max"], y0=fam, y1=fam, line=dict(color=LIGHT, width=2))
    jit = np.random.default_rng(1)
    for cfg, col in CONFIG_COLOR.items():
        sub = e[(e["config"] == cfg) & e["families"].isin(g.index)]
        fig.add_scatter(x=sub["trl"] + jit.uniform(-0.15, 0.15, len(sub)), y=sub["families"], mode="markers", name=cfg,
                        marker=dict(size=7, color=col, opacity=0.55, line=dict(color="white", width=1)),
                        text=sub["case_id"], hovertemplate="%{text}<br>%{y}: TRL %{x:.0f}<extra>" + cfg + "</extra>")
    fig.add_scatter(x=g["mean"], y=g.index, mode="markers", name="Mean TRL",
                    marker=dict(symbol="diamond", size=11, color=INK, line=dict(color="white", width=1.5)),
                    customdata=g["count"], hovertemplate="%{y}<br>mean TRL <b>%{x:.1f}</b> (n=%{customdata})<extra></extra>")
    fig.update_xaxes(range=[0.5, 9.5], dtick=1, title="TRL (cases with observed TRL; component-derived values excluded)")
    fig.update_yaxes(showgrid=False, automargin=True, categoryorder="array", categoryarray=list(g.index))
    return base(fig, 26 * len(g) + 150, None)


# ----------------------------------------------------------------------------
# Centralised vs decentralised comparison
# ----------------------------------------------------------------------------
def fig_config_compare(d):
    rows = []
    for cfg in ["Centralised", "Decentralised"]:
        sub = d[d["config"] == cfg]
        if not len(sub):
            continue
        for lab, col in EVIDENCE_DIMS:
            rows.append((cfg, lab, sub[col].mean() * 100, int(sub[col].sum()), len(sub)))
    if not rows:
        return empty()
    r = pd.DataFrame(rows, columns=["cfg", "dim", "pct", "k", "n"])
    fig = go.Figure()
    for cfg in r["cfg"].unique():
        s_ = r[r["cfg"] == cfg]
        fig.add_bar(y=s_["dim"], x=s_["pct"], orientation="h", name=f"{cfg} (n={s_['n'].iloc[0]})",
                    marker=dict(color=CONFIG_COLOR[cfg], cornerradius=3), customdata=np.stack([s_["k"], s_["n"]], axis=1),
                    hovertemplate="%{y}: <b>%{x:.0f}%</b> (%{customdata[0]} of %{customdata[1]})<extra>" + cfg + "</extra>")
    fig.update_layout(barmode="group")
    fig.update_xaxes(title="% of cases reporting", ticksuffix="%", range=[0, 100])
    fig.update_yaxes(autorange="reversed", showgrid=False, automargin=True)
    return base(fig, 420, None)


# ----------------------------------------------------------------------------
# Strands and decentralised system types (water reuse / wastewater / drinking water)
# ----------------------------------------------------------------------------
def fig_strand_types(d):
    """cases per decentralised system type, stacked by literature strand"""
    if d.empty:
        return empty()
    e = d[["case_id", "system_type", "strand"]].explode("system_type")
    g = e.groupby(["system_type", "strand"])["case_id"].nunique().unstack(fill_value=0)
    g = g.loc[g.sum(axis=1).sort_values().index]
    fig = go.Figure()
    for st in [s_ for s_ in STRAND_COLOR if s_ in g.columns]:
        fig.add_bar(y=g.index, x=g[st], orientation="h", name=st, marker=dict(color=STRAND_COLOR[st], cornerradius=3),
                    hovertemplate="%{y}<br><b>%{x}</b> cases<extra>" + st + "</extra>")
    fig.update_layout(barmode="stack")
    fig.update_xaxes(title="Cases")
    fig.update_yaxes(showgrid=False, automargin=True)
    return base(fig, 34 * len(g) + 120, None)


def fig_strand_kpi_bars(d, col):
    """share of cases (per strand) for the items of a coded column - grouped bars, one colour per strand"""
    if d.empty:
        return empty()
    e = explode(d, col).merge(d[["case_id", "strand"]], on="case_id")
    e = e[~e[col].isin(EMPTY_LABELS)]
    tot = d.groupby("strand")["case_id"].nunique()
    g = e.groupby([col, "strand"])["case_id"].nunique().unstack(fill_value=0)
    g = g.loc[order_items(g.index, col)]
    fig = go.Figure()
    for st in [s_ for s_ in STRAND_COLOR if s_ in g.columns]:
        pct = g[st] / tot[st] * 100
        fig.add_bar(x=g.index, y=pct, name=f"{st} (n={tot[st]})", marker=dict(color=STRAND_COLOR[st], cornerradius=3),
                    text=[f"{v:.0f}%" if v else "" for v in pct], textposition="outside", cliponaxis=False,
                    textfont=dict(size=10, color=INK2), customdata=g[st],
                    hovertemplate="%{x}: <b>%{y:.0f}%</b> (%{customdata} cases)<extra>" + st + "</extra>")
    fig.update_layout(barmode="group", bargroupgap=0.06)
    fig.update_yaxes(title="% of the strand's cases", ticksuffix="%")
    fig.update_xaxes(showgrid=False, tickangle=-20 if len(g) > 5 else 0)
    return base(fig, 360, None)


# ----------------------------------------------------------------------------
# Literature search methodology
# ----------------------------------------------------------------------------
def fig_search_funnel(rows):
    """rows: list of dicts(strand, records, relevant, extracted) -> grouped bars per strand (screening funnel)"""
    stages = [("records", "Records identified (after de-duplication)", LIGHT), ("relevant", "Relevant after screening", CYAN),
              ("extracted", "Full text extracted (87-field template)", TEAL)]
    fig = go.Figure()
    for key, lab, col in stages:
        fig.add_bar(x=[r["strand"] for r in rows], y=[r[key] for r in rows], name=lab, marker=dict(color=col, cornerradius=3),
                    text=[r[key] for r in rows], textposition="outside", cliponaxis=False, textfont=dict(size=11, color=INK2),
                    hovertemplate="%{x}<br>" + lab + ": <b>%{y}</b><extra></extra>")
    fig.update_layout(barmode="group", bargroupgap=0.08)
    fig.update_yaxes(title="Studies / records")
    fig.update_xaxes(showgrid=False)
    return base(fig, 360, None)


# ----------------------------------------------------------------------------
# IPLs (SOLUCIR pilot plants) vs literature
# ----------------------------------------------------------------------------
def fig_ipl_compare(rows, title_lit="Literature (selection)"):
    """rows: list of (category, ipl_pct, ipl_n, ipl_den, lit_pct, lit_n, lit_den) -> horizontal grouped bars"""
    if not rows:
        return empty("No data")
    cats = [r[0] for r in rows][::-1]
    fig = go.Figure()
    fig.add_bar(y=cats, x=[r[4] for r in rows][::-1], orientation="h", name=title_lit, marker=dict(color=PURPLE, cornerradius=3),
                text=[f"{r[4]:.0f}%" for r in rows][::-1], textposition="outside", cliponaxis=False,
                textfont=dict(size=10, color=INK2), customdata=[[r[5], r[6]] for r in rows][::-1],
                hovertemplate="%{y}: <b>%{x:.0f}%</b> (%{customdata[0]} of %{customdata[1]} cases)<extra>Literature</extra>")
    fig.add_bar(y=cats, x=[r[1] for r in rows][::-1], orientation="h", name="SOLUCIR IPLs", marker=dict(color=TEAL, cornerradius=3),
                text=[f"{r[1]:.0f}%" for r in rows][::-1], textposition="outside", cliponaxis=False,
                textfont=dict(size=10, color=INK2), customdata=[[r[2], r[3]] for r in rows][::-1],
                hovertemplate="%{y}: <b>%{x:.0f}%</b> (%{customdata[0]} of %{customdata[1]} IPLs)<extra>IPLs</extra>")
    fig.update_layout(barmode="group", bargroupgap=0.05)
    fig.update_xaxes(title="% with data", ticksuffix="%", range=[0, 115])
    fig.update_yaxes(showgrid=False, automargin=True)
    return base(fig, 46 * len(rows) + 110, None)


def fig_ipl_removal(rows):
    """rows: list of (parameter, ipl_median, ipl_n, lit_median, lit_n, review_value or None)"""
    if not rows:
        return empty("No removal data")
    par = [r[0] for r in rows]
    fig = go.Figure()
    fig.add_bar(x=par, y=[r[3] for r in rows], name="Literature median", marker=dict(color=PURPLE, cornerradius=3),
                text=[f"{v:.0f}%<br>n={n}" if v == v else "" for v, n in ((r[3], r[4]) for r in rows)], textposition="outside",
                cliponaxis=False, textfont=dict(size=10, color=INK2))
    fig.add_bar(x=par, y=[r[1] for r in rows], name="IPL median", marker=dict(color=TEAL, cornerradius=3),
                text=[f"{v:.0f}%<br>n={n}" if v == v else "" for v, n in ((r[1], r[2]) for r in rows)], textposition="outside",
                cliponaxis=False, textfont=dict(size=10, color=INK2))
    rv = [(r[0], r[5]) for r in rows if r[5] is not None]
    if rv:
        fig.add_scatter(x=[a for a, _ in rv], y=[b for _, b in rv], mode="markers", name="Review value (report Table 8)",
                        marker=dict(symbol="line-ew-open", size=34, color=MAGENTA, line=dict(width=3)))
    fig.update_layout(barmode="group", bargroupgap=0.08)
    fig.update_yaxes(title="Median removal (%)", range=[0, 118], ticksuffix="%")
    fig.update_xaxes(showgrid=False)
    return base(fig, 360, None)


# ----------------------------------------------------------------------------
# Official census of decentralised wastewater systems (Europe, country level)
# ----------------------------------------------------------------------------
# sequential scales of the census maps: light = low, dark = high (same colours on the map and on the bars)
CENSUS_SCALES = {
    "plants": ["#fff5d6", "#fde29a", "#f9b84a", "#f08a2c", "#d9531e", "#a8201a"],   # Map 1 (small collective plants)
    "systems": ["#eef6fb", "#c4e0f0", "#7fbfe0", "#3a94c8", "#1c6aa3", "#0b3c6b"],  # Maps 2a / 3a (number of systems)
    "pe": ["#eefaf8", "#bfe9e2", "#7fd0c5", "#2fae9f", "#14806f", "#0a4f45"],       # Maps 2b / 3b (PE served)
    "pct": ["#f5f0fc", "#ddcdf6", "#b99be9", "#8f66d4", "#6a3fb5", "#45237f"],      # shares (%)
}
CENSUS_SCALE_OF = {"small_plants": "plants", "small_capacity": "plants", "dec_systems": "systems", "ias_systems": "systems",
                   "dec_pe": "pe", "ias_pe": "pe", "load_untreated": "pe"}
ZERO_GREY = "#e3e6ea"
# label positions (lon, lat) for the census countries
CENTROID = {"AUT": (14.6, 47.6), "BEL": (4.6, 50.6), "BGR": (25.3, 42.7), "HRV": (16.0, 45.4), "CYP": (33.2, 35.0),
            "CZE": (15.4, 49.8), "DNK": (9.3, 56.1), "EST": (25.6, 58.7), "FIN": (26.0, 63.0), "FRA": (2.5, 46.6),
            "DEU": (10.4, 51.1), "GRC": (22.0, 39.3), "HUN": (19.4, 47.2), "ISL": (-18.6, 64.9), "IRL": (-8.1, 53.2),
            "ITA": (12.6, 42.8), "LVA": (24.8, 56.9), "LTU": (23.9, 55.3), "LUX": (6.1, 49.8), "MLT": (14.4, 35.9),
            "NLD": (5.6, 52.2), "NOR": (9.5, 61.5), "POL": (19.4, 52.1), "PRT": (-8.2, 39.6), "ROU": (24.9, 45.9),
            "SVK": (19.5, 48.7), "SVN": (14.8, 46.1), "ESP": (-3.6, 40.2), "SWE": (15.5, 62.5), "CHE": (8.2, 46.8)}


def _europe_geo(fig):
    fig.update_geos(scope="europe", projection_type="natural earth", lataxis_range=[34, 71], lonaxis_range=[-25, 35],
                    showcountries=True, countrycolor="#ffffff", showland=True, landcolor="#f1f2f4", showocean=True,
                    oceancolor="#ffffff", showframe=False, showcoastlines=False, bgcolor="rgba(0,0,0,0)")


BASIS_SYMBOL = [  # data basis of the census value -> marker on the map (replaces the hatching of the report maps)
    (r"national|destatis|ypeka|register", "National count / register", "circle", "#1f2933"),
    (r"÷|served", "People served ÷ 2.9", "square", "#52606d"),
    (r"extrapol", "Extrapolated", "diamond", "#C651BF"),
    (r"leaf", "LeAF 2006", "triangle-up", "#7B2FBF"),
    (r"uwwtd|waterbase", "UWWTD Waterbase 2022-23", "circle-open", "#52606d"),
]


def _basis_class(text):
    t = str(text).lower()
    for rx, lab, sym, col in BASIS_SYMBOL:
        if re.search(rx, t):
            return lab, sym, col
    return "Other", "x", "#8a94a0"


def _legend_item(fig, name, color, symbol="square", size=12, group=None, line=None):
    """legend entry without data (explains colours that are not traces)"""
    fig.add_scattergeo(lon=[None], lat=[None], mode="markers", name=name, legendgroup=group, hoverinfo="skip",
                       marker=dict(symbol=symbol, size=size, color=color, line=line or dict(color="#ffffff", width=0)))


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[k:k + 2], 16) for k in (0, 2, 4))


def _interp(stops, t):
    """colour at position t (0-1) of an evenly spaced list of hex stops"""
    if t != t:
        return ZERO_GREY
    t = min(max(t, 0.0), 1.0) * (len(stops) - 1)
    k = min(int(t), len(stops) - 2)
    a, b = _hex(stops[k]), _hex(stops[k + 1])
    w = t - k
    return "#%02x%02x%02x" % tuple(round(a[n] + (b[n] - a[n]) * w) for n in range(3))


def _short(v, unit):
    if v != v:
        return ""
    if unit == "%":
        return f"{v:.0f}%" if v >= 1 or v == 0 else f"{v:.1f}%"
    return f"{v / 1e6:.1f}M" if v >= 1e6 else f"{v / 1e3:.0f}k" if v >= 1e3 else f"{v:.0f}"


def census_colours(c, ind, unit, log):
    """-> (stops, t per country, tmin, tmax, transform) shared by the map and the bar chart"""
    stops = CENSUS_SCALES["pct" if unit == "%" else CENSUS_SCALE_OF.get(ind, "systems")]
    v = c[ind].astype(float)
    pos = v.where(v > 0)
    f = (lambda x: np.log10(x)) if log else (lambda x: x)
    fv = f(pos)
    lo, hi = (np.nanmin(fv), np.nanmax(fv)) if fv.notna().any() else (0, 1)
    if log:
        # start the scale at the 10th percentile so that the large countries do not all get the darkest shades;
        # the few smallest values are shown in the lightest colour
        lo = np.nanquantile(fv, 0.10) if fv.notna().sum() >= 5 else lo
    else:
        lo = 0.0
    t = (fv - lo) / ((hi - lo) or 1)
    return stops, t, lo, hi, f


def fig_census_map(c, ind, label, unit, fmt, log=False, height=600, selected=None):
    if c.empty:
        return empty("Census file not found (data/Decentralised_WWT_Europe_results.xlsx)")
    stops, t, lo, hi, f = census_colours(c, ind, unit, log)
    v = c[ind].astype(float)
    hover = [f"<b>{n}</b><br>{label}: <b>" + (format(x, fmt) if pd.notna(x) else "n.a.") + ("%" if unit == "%" and pd.notna(x) else f" {unit}")
             + f"<br>Data basis: {b}" for n, x, b in zip(c["country"], v, c["basis"].fillna("-"))]
    scale = [[k / (len(stops) - 1), s_] for k, s_ in enumerate(stops)]
    tick = {}
    if log:
        vals = [x for x in np.arange(np.ceil(lo), np.floor(hi) + 1)]
        vals = [lo] + vals if not vals or vals[0] - lo > 0.3 else vals
        tick = dict(tickvals=vals, ticktext=[("≤ " if x == lo else "") + _short(10 ** x, "") for x in vals])
    pos = v > 0
    fig = go.Figure()
    # zero / not reported in grey, the others on the shared scale
    fig.add_choropleth(locations=c.loc[~pos, "iso3"], z=[0] * int((~pos).sum()), locationmode="ISO-3",
                       colorscale=[[0, ZERO_GREY], [1, ZERO_GREY]], showscale=False, marker_line_color="#ffffff",
                       marker_line_width=0.8, text=[h for h, p in zip(hover, pos) if not p], hovertemplate="%{text}<extra></extra>")
    fig.add_choropleth(locations=c.loc[pos, "iso3"], z=np.clip(f(v[pos]), lo, hi), zmin=lo, zmax=hi, locationmode="ISO-3", colorscale=scale,
                       marker_line_color="#ffffff", marker_line_width=0.8, text=[h for h, p in zip(hover, pos) if p],
                       hovertemplate="%{text}<extra></extra>",
                       showlegend=False,
                       colorbar=dict(title=dict(text=label.split(" (")[0].replace(" - final census", "") + "<br>" +
                                                ("%" if unit == "%" else unit) + (" · log scale" if log else ""),
                                                font=dict(size=10)),
                                     thickness=12, len=0.62, y=0.6, ticksuffix="%" if unit == "%" else "", **tick))
    # value labels on the countries (as in the report maps)
    lab = c[c["iso3"].isin(CENTROID)]
    fig.add_scattergeo(lon=[CENTROID[i][0] for i in lab["iso3"]], lat=[CENTROID[i][1] for i in lab["iso3"]], mode="text",
                       text=[_short(x, unit) for x in lab[ind].astype(float)], hoverinfo="skip", showlegend=False,
                       textfont=dict(size=10, color=[("#ffffff" if tt > 0.55 else INK) for tt in t[lab.index].fillna(0)]))
    # data basis markers (as the * / hatching / dagger of the report maps); not for shares (all UWWTD)
    if unit != "%":
        src = c["src_small"] if ind in ("small_plants", "small_capacity") else c["basis"]
        cls = [(_basis_class(s_), i) for s_, i in zip(src, c["iso3"]) if i in CENTROID]
        for lab_, sym, col in sorted({k for k, _ in cls}):
            isos = [i for k, i in cls if k[0] == lab_]
            fig.add_scattergeo(lon=[CENTROID[i][0] + 1.6 for i in isos], lat=[CENTROID[i][1] + 0.9 for i in isos], mode="markers",
                               name=lab_, legendgroup="basis", legendgrouptitle_text="Data basis:", hoverinfo="skip",
                               marker=dict(symbol=sym, size=7, color=col, line=dict(color="#ffffff", width=0.8)))
    _legend_item(fig, "0 / not reported", ZERO_GREY, group="col", line=dict(color="#c4c9cf", width=1))
    _legend_item(fig, "Not in the census", "#f1f2f4", group="col", line=dict(color="#c4c9cf", width=1))
    if selected:
        row = c[c["country"] == selected]
        if len(row):
            fig.add_choropleth(locations=row["iso3"], z=[1], locationmode="ISO-3",
                               colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]], showscale=False, showlegend=False,
                               marker_line_color=MAGENTA, marker_line_width=3.2, hoverinfo="skip")
    _europe_geo(fig)
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)", showlegend=True,
                      font=dict(family=FONT, color=INK2, size=12), clickmode="event",
                      legend=dict(orientation="h", yanchor="top", y=0.0, xanchor="left", x=0.0, font=dict(size=10, color=INK2),
                                  bgcolor="rgba(255,255,255,0.85)", itemclick=False, itemdoubleclick=False))
    fig.add_annotation(text="Numbers on the map = value of the country · click a country (or a bar) to select it",
                       x=0, y=1.0, xref="paper", yref="paper", showarrow=False, xanchor="left", font=dict(size=10, color=MUTED))
    return fig


def fig_census_rank(c, ind, label, unit, fmt, log=False, top=30, selected=None):
    if c.empty:
        return empty()
    stops, t, _, _, _ = census_colours(c, ind, unit, log)
    s = c[["country", ind]].assign(_t=t).dropna(subset=[ind]).sort_values(ind).tail(top)
    cols = [(_interp(stops, tt) if v > 0 else ZERO_GREY) for v, tt in zip(s[ind], s["_t"])]
    sel = [n == selected for n in s["country"]]
    fig = go.Figure(go.Bar(y=s["country"], x=s[ind], orientation="h", showlegend=False,
                           marker=dict(color=cols, cornerradius=3,
                                       line=dict(color=[MAGENTA if q else "rgba(0,0,0,0.12)" for q in sel],
                                                 width=[3 if q else 0.5 for q in sel]),
                                       opacity=[1 if (q or not selected) else 0.45 for q in sel]),
                           text=[format(v, fmt) + ("%" if unit == "%" else "") for v in s[ind]], textposition="outside",
                           cliponaxis=False, textfont=dict(size=10, color=INK2),
                           hovertemplate="%{y}: <b>%{x:" + fmt + "}</b><extra></extra>"))
    fig.update_xaxes(title=unit + (" (log scale, as the map)" if log else ""), showgrid=True, type="log" if log else "linear")
    fig.update_yaxes(showgrid=False, automargin=True, tickvals=list(s["country"]),
                     ticktext=[f"<b>{n}</b>" if n == selected else n for n in s["country"]])
    fig = base(fig, 18 * len(s) + 90, None)
    fig.update_layout(showlegend=False, clickmode="event")
    return fig


def fig_census_vs_lit(lc, scope_label, selected=None):
    """bubble chart: decentralised systems (census) vs literature cases, per country"""
    if lc.empty:
        return empty()
    x = lc[lc["dec_systems"] > 0].copy()
    med_x, med_y = x["dec_systems"].median(), x["cases"].median()
    under = (x["dec_systems"] >= med_x) & (x["cases"] <= med_y)
    fig = go.Figure()
    for flag, col, name in [(False, BLUE, "Other countries"), (True, MAGENTA, "Many systems, little literature")]:
        s = x[under == flag]
        fig.add_scatter(x=s["dec_systems"], y=s["cases"] + 0.6, mode="markers+text", name=name, text=s["iso3"],
                        textposition="top center", textfont=dict(size=10, color=INK2),
                        marker=dict(size=np.sqrt(s["dec_pe"].fillna(0) / 2e4) + 7, color=col, opacity=0.75,
                                    line=dict(color="#fff", width=1)),
                        customdata=np.c_[s["country"], s["cases"], s["studies"], s["dec_pe"].fillna(0), s["basis"].fillna("-")],
                        hovertemplate="<b>%{customdata[0]}</b><br>Decentralised systems: %{x:,.0f}<br>PE served: %{customdata[3]:,.0f}"
                                      "<br>Literature: %{customdata[1]} cases / %{customdata[2]} studies<br>Census basis: %{customdata[4]}"
                                      "<extra></extra>")
    for pe in (1e5, 1e6, 1e7):  # bubble size legend
        fig.add_scatter(x=[None], y=[None], mode="markers", name=(f"{pe / 1e6:g} M PE" if pe >= 1e6 else "100k PE"),
                        legendgroup="size", legendgrouptitle_text="Bubble size = PE served:",
                        marker=dict(size=np.sqrt(pe / 2e4) + 7, color="rgba(0,0,0,0)", line=dict(color=MUTED, width=1)))
    if selected:
        s = x[x["country"] == selected]
        if len(s):
            fig.add_scatter(x=s["dec_systems"], y=s["cases"] + 0.6, mode="markers", name=f"Selected: {selected}", hoverinfo="skip",
                            marker=dict(size=np.sqrt(s["dec_pe"].fillna(0) / 2e4) + 14, color="rgba(0,0,0,0)",
                                        line=dict(color="#1f2933", width=3)))
    fig.add_vline(x=med_x, line=dict(color=LIGHT, dash="dot"))
    fig.add_hline(y=med_y + 0.6, line=dict(color=LIGHT, dash="dot"))
    fig.update_xaxes(type="log", title="Decentralised systems in the country (official census, log scale)")
    fig.update_yaxes(type="log", title=f"Literature cases ({scope_label}) + 0.6, log scale")
    fig = base(fig, 560, None)
    fig.update_layout(clickmode="event", legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="left", x=0,
                                                     font=dict(size=10, color=INK2)))
    fig.add_annotation(text="dotted lines = medians", x=1, y=1.02, xref="paper", yref="paper", showarrow=False,
                       xanchor="right", font=dict(size=10, color=MUTED))
    return fig


def fig_census_gap_map(lc, height=560, selected=None):
    """literature cases per 100,000 decentralised systems (low = under-studied)"""
    if lc.empty:
        return empty()
    v = lc["cases_per_100k"]
    z = np.log10(v + 0.05)
    hover = [f"<b>{n}</b><br>{c:.0f} literature cases for {s:,.0f} systems<br><b>{x:.2f}</b> cases per 100,000 systems"
             for n, c, s, x in zip(lc["country"], lc["cases"], lc["dec_systems"], v.fillna(0))]
    vals = [-1, 0, 1, 2]
    fig = go.Figure(go.Choropleth(locations=lc["iso3"], z=z, locationmode="ISO-3",
                                  colorscale=[[0, MAGENTA], [0.35, "#efc6ec"], [0.55, "#f4f1f8"], [0.75, "#a6e1d9"], [1, TEAL]],
                                  marker_line_color="#ffffff", marker_line_width=0.8, text=hover, hovertemplate="%{text}<extra></extra>",
                                  showlegend=False,
                                  colorbar=dict(title=dict(text="Literature cases per<br>100,000 decentralised<br>systems (log)",
                                                           font=dict(size=10)), thickness=12, len=0.6, y=0.6,
                                                tickvals=vals, ticktext=["0.1", "1", "10", "100"])))
    _legend_item(fig, "Under-studied (few cases for many systems)", MAGENTA)
    _legend_item(fig, "Well studied", TEAL)
    _legend_item(fig, "Not in the census", "#f1f2f4", line=dict(color="#c4c9cf", width=1))
    if selected:
        row = lc[lc["country"] == selected]
        if len(row):
            fig.add_choropleth(locations=row["iso3"], z=[1], locationmode="ISO-3",
                               colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]], showscale=False, showlegend=False,
                               marker_line_color="#1f2933", marker_line_width=3, hoverinfo="skip")
    _europe_geo(fig)
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)", showlegend=True,
                      font=dict(family=FONT, color=INK2, size=12), clickmode="event",
                      legend=dict(orientation="h", yanchor="top", y=0.0, xanchor="left", x=0, font=dict(size=10, color=INK2),
                                  itemclick=False, itemdoubleclick=False))
    return fig


def fig_size_classes(c):
    """UWWTD plants by size class per country (stacked, % of plants)"""
    if c.empty:
        return empty()
    k = [("n_lt1000", "< 1,000 PE", MAGENTA), ("n_1000_2000", "1,000-2,000 PE", LILAC),
         ("n_2000_10000", "2,000-10,000 PE", CYAN), ("n_ge10000", "≥ 10,000 PE", BLUE)]
    s = c.dropna(subset=["n_ge10000"]).copy()
    tot = s[[a for a, _, _ in k]].sum(axis=1)
    s = s.assign(_o=s["pct_small_plants"]).sort_values("_o")
    fig = go.Figure()
    for col, lab, colr in k:
        fig.add_bar(y=s["country"], x=s[col] / tot.loc[s.index] * 100, orientation="h", name=lab, marker=dict(color=colr),
                    customdata=s[col], hovertemplate="%{y} · " + lab + ": %{customdata:,.0f} plants (%{x:.1f}%)<extra></extra>")
    fig.update_layout(barmode="stack")
    fig.update_xaxes(title="% of UWWTD plants", ticksuffix="%", range=[0, 100])
    fig.update_yaxes(showgrid=False, automargin=True)
    return base(fig, 18 * len(s) + 110, None)


def fig_perf_by_size(perf, ipl_rows=None):
    """median removal by plant size class (UWWTD) with IPL and literature medians as markers"""
    if perf.empty:
        return empty()
    par = perf["parameter"].tolist()
    fig = go.Figure()
    for col, lab, colr in [("lt2000", "UWWTD plants < 2,000 PE", MAGENTA), ("2000_10000", "2,000-10,000 PE", CYAN),
                           ("ge10000", "≥ 10,000 PE", BLUE)]:
        fig.add_bar(x=par, y=perf[col], name=lab, marker=dict(color=colr, cornerradius=3),
                    text=[f"{v:.0f}%" for v in perf[col]], textposition="outside", cliponaxis=False,
                    textfont=dict(size=10, color=INK2), hovertemplate="%{x}: <b>%{y:.1f}%</b><extra>" + lab + "</extra>")
    if ipl_rows:
        m = {"BOD/COD": ["BOD5", "COD"], "Total nitrogen": ["Total nitrogen (N)"], "Total phosphorus": ["Total phosphorus (P)"]}
        for idx, lab, sym, colr in [(1, "SOLUCIR IPLs (median)", "diamond", TEAL), (3, "Literature cases (median)", "circle", PURPLE)]:
            xs, ys, ns = [], [], []
            for r in ipl_rows:
                for p in m.get(r[0], []):
                    if r[idx] == r[idx]:
                        xs.append(p); ys.append(r[idx]); ns.append(r[idx + 1])
            if xs:
                fig.add_scatter(x=xs, y=ys, mode="markers", name=lab, customdata=ns,
                                marker=dict(symbol=sym, size=13, color=colr, line=dict(color="#fff", width=1.5)),
                                hovertemplate="%{x}: <b>%{y:.0f}%</b> (n=%{customdata})<extra>" + lab + "</extra>")
    fig.update_layout(barmode="group", bargroupgap=0.06)
    fig.update_yaxes(title="Median removal (%)", range=[0, 112], ticksuffix="%")
    fig.update_xaxes(showgrid=False)
    return base(fig, 380, None)
