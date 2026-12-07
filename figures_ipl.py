"""SOLUCIR IPL dashboard - figure builders (same style and palette as figures.py)."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go

import figures as F
from figures import base, empty, TEAL, CYAN, BLUE, PURPLE, VIOLET, MAGENTA, LILAC, LIGHT, INK, INK2, MUTED, FONT, PALETTE
from ipl_prep import MISSING, SCHEME, OUTCOMES

MISS_COLOR = {"Not known": "#c9ced5", "Not applicable": "#dde1e6", "No answer": "#eceef1"}
COUNTRY_COLOR = {"Spain": TEAL, "Greece": CYAN, "Germany": BLUE, "Netherlands": PURPLE, "France": MAGENTA}
TECH_COLOR = {"Membrane": BLUE, "Anaerobic": VIOLET, "Nature-based": TEAL, "Source separation": MAGENTA,
              "Rainwater harvesting": CYAN, "Desalination": LILAC}


def _order(index, items=None):
    idx = list(index)
    main = [i for i in (items or []) if i in idx] + sorted([i for i in idx if i not in (items or []) and i not in MISSING],
                                                            key=lambda x: -0 if False else 0)
    main = list(dict.fromkeys(main))
    return main + [m for m in MISSING if m in idx]


def fig_counts(counts, total, items=None, color=TEAL, height=None, horizontal=True):
    """bar chart of answer counts; 'Not known' / 'Not applicable' / 'No answer' in grey at the end (never as zero)"""
    if counts is None or len(counts) == 0:
        return empty("No answers", height=220)
    order = _order(counts.index, items)
    if not items:
        main = sorted([o for o in order if o not in MISSING], key=lambda x: -counts[x])
        order = main + [o for o in order if o in MISSING]
    c = counts.reindex(order).fillna(0)
    cols = [MISS_COLOR.get(k, color) for k in c.index]
    txt = [f"{int(v)} ({v / total * 100:.0f}%)" if total else str(int(v)) for v in c.values]
    if horizontal:
        fig = go.Figure(go.Bar(y=list(c.index)[::-1], x=list(c.values)[::-1], orientation="h",
                               marker=dict(color=cols[::-1], cornerradius=3), text=txt[::-1], textposition="outside",
                               cliponaxis=False, textfont=dict(size=10, color=INK2),
                               hovertemplate="%{y}: <b>%{x}</b> IPLs<extra></extra>"))
        fig.update_xaxes(title="IPLs", dtick=2 if c.max() > 6 else 1, range=[0, c.max() * 1.25 + 0.5])
        fig.update_yaxes(showgrid=False, automargin=True)
        return base(fig, height or (30 * len(c) + 70), None, legend=False)
    fig = go.Figure(go.Bar(x=list(c.index), y=list(c.values), marker=dict(color=cols, cornerradius=3), text=txt,
                           textposition="outside", cliponaxis=False, textfont=dict(size=10, color=INK2),
                           hovertemplate="%{x}: <b>%{y}</b> IPLs<extra></extra>"))
    fig.update_yaxes(title="IPLs", range=[0, c.max() * 1.25 + 0.5])
    fig.update_xaxes(showgrid=False)
    return base(fig, height or 300, None, legend=False)


def list_counts(d, col):
    return pd.Series([v for x in d[col] for v in x], dtype=object).value_counts()


def fig_country_stack(d, col, items=None):
    """counts of a single-value column stacked by country"""
    if d.empty:
        return empty()
    g = d.groupby([col, "country"])["ipl"].count().unstack(fill_value=0)
    order = _order(g.index, items)
    g = g.reindex(order).fillna(0)
    fig = go.Figure()
    for ctry in [c for c in COUNTRY_COLOR if c in g.columns]:
        fig.add_bar(x=g.index, y=g[ctry], name=ctry, marker=dict(color=COUNTRY_COLOR[ctry]),
                    hovertemplate="%{x} · " + ctry + ": <b>%{y}</b><extra></extra>")
    fig.update_layout(barmode="stack")
    fig.update_yaxes(title="IPLs", dtick=1 if g.sum(axis=1).max() <= 8 else 2)
    fig.update_xaxes(showgrid=False)
    return base(fig, 300, None)


def fig_matrix(d, col, items, title_x="", color=TEAL, height=None):
    """IPL x items matrix (1 = yes)"""
    if d.empty:
        return empty()
    z = [[1 if it in row else 0 for it in items] for row in d[col]]
    txt = [["●" if v else "" for v in r] for r in z]
    fig = go.Figure(go.Heatmap(z=z, x=items, y=d["label"], colorscale=[[0, "#f6f7f9"], [1, color]], showscale=False,
                               xgap=3, ygap=3, text=txt, texttemplate="%{text}", textfont=dict(color="#ffffff", size=12),
                               hovertemplate="%{y}<br>%{x}: %{z}<extra></extra>"))
    tot = np.array(z).sum(axis=0)
    fig.update_xaxes(side="top", tickangle=-30, ticktext=[f"{it} ({n})" for it, n in zip(items, tot)], tickvals=items,
                     showgrid=False, title=title_x)
    fig.update_yaxes(autorange="reversed", showgrid=False, automargin=True)
    return base(fig, height or (24 * len(d) + 150), None, legend=False)


def fig_trl_srl(d):
    x = d.dropna(subset=["trl"])
    if x.empty:
        return empty()
    fig = go.Figure()
    jit = {k: (i % 3 - 1) * 0.12 for i, k in enumerate(x["ipl"])}
    for ctry in [c for c in COUNTRY_COLOR if c in set(x["country"])]:
        s = x[x["country"] == ctry]
        srl = s["srl"].fillna(0)
        fig.add_scatter(x=s["trl"] + [jit[i] for i in s["ipl"]], y=srl + [jit[i] for i in s["ipl"]], mode="markers+text",
                        name=ctry, text=s["ipl"], textposition="top center", textfont=dict(size=9, color=INK2),
                        marker=dict(size=13, color=COUNTRY_COLOR[ctry], line=dict(color="#fff", width=1),
                                    symbol=["circle" if v == v else "circle-open" for v in s["srl"]]),
                        customdata=np.c_[s["label"], s["trl"], s["srl"].fillna(-1)],
                        hovertemplate="%{customdata[0]}<br>TRL %{customdata[1]} · SRL %{customdata[2]}<extra></extra>")
    fig.add_annotation(text="SRL = 0: not known / no answer", x=1, y=0.02, xref="paper", yref="paper", showarrow=False,
                       xanchor="right", font=dict(size=10, color=MUTED))
    fig.update_xaxes(title="TRL (Q.26)", range=[4.5, 9.6], dtick=1)
    fig.update_yaxes(title="SRL (Q.44)", range=[-0.6, 9.6], dtick=1)
    return base(fig, 400, None)


def fig_removal(d, lit=None):
    """removal efficiencies per IPL (BOD/COD, TSS, N, P) with literature reference lines"""
    cols = [("rem_bod", "BOD/COD", TEAL), ("rem_tss", "TSS", CYAN), ("rem_n", "Nitrogen", BLUE), ("rem_p", "Phosphorus", PURPLE)]
    x = d[d[[c for c, _, _ in cols]].notna().any(axis=1)]
    if x.empty:
        return empty("No removal efficiencies reported in this selection")
    fig = go.Figure()
    for c, lab, colr in cols:
        fig.add_bar(x=x["label"], y=x[c], name=lab, marker=dict(color=colr, cornerradius=2),
                    hovertemplate="%{x}<br>" + lab + ": <b>%{y:.0f}%</b><extra></extra>")
    for k, (val, lab) in enumerate(lit or []):
        fig.add_hline(y=val, line=dict(color=MAGENTA, dash="dot", width=1.2),
                      annotation_text=lab, annotation_position="right", annotation_font=dict(size=9, color=MAGENTA))
    fig.update_layout(barmode="group", bargroupgap=0.05)
    fig.update_yaxes(title="Removal (%)", range=[0, 110], ticksuffix="%")
    fig.update_xaxes(showgrid=False, tickangle=-30)
    return base(fig, 400, None)


def fig_capex_flow(d):
    x = d.dropna(subset=["capex", "flow"])
    x = x[(x["capex"] > 0) & (x["flow"] > 0)]
    if x.empty:
        return empty("CAPEX and flow both reported for no IPL in this selection")
    fig = go.Figure()
    main = x["treatment"].map(lambda t: t[0] if t else "Not specified")
    for tech in dict.fromkeys(main):
        s = x[main == tech]
        fig.add_scatter(x=s["flow"], y=s["capex"], mode="markers+text", name=tech, text=s["ipl"], textposition="top center",
                        textfont=dict(size=9, color=INK2), marker=dict(size=14, color=TECH_COLOR.get(tech, LIGHT),
                                                                       line=dict(color="#fff", width=1)),
                        customdata=np.c_[s["label"], (s["capex"] / s["flow"]).round(0)],
                        hovertemplate="%{customdata[0]}<br>Flow %{x:,.1f} m³/d · CAPEX € %{y:,.0f}<br>"
                                      "€ %{customdata[1]:,.0f} per m³/d<extra></extra>")
    fig.update_xaxes(type="log", title="Flow (m³/d, log)")
    fig.update_yaxes(type="log", title="CAPEX (€, log)")
    fig.add_annotation(text="colour = first technology of the IPL", x=1, y=1.02, xref="paper", yref="paper", showarrow=False,
                       xanchor="right", font=dict(size=10, color=MUTED))
    return base(fig, 400, None)


def fig_value_bars(d, col, unit, color=TEAL, fmt=",.0f", ref=None):
    x = d.dropna(subset=[col]).sort_values(col)
    if x.empty:
        return empty("Not reported in this selection", height=240)
    fig = go.Figure(go.Bar(y=x["label"], x=x[col], orientation="h", marker=dict(color=color, cornerradius=3),
                           text=[format(v, fmt) for v in x[col]], textposition="outside", cliponaxis=False,
                           textfont=dict(size=10, color=INK2), hovertemplate="%{y}: <b>%{x:" + fmt + "}</b> " + unit + "<extra></extra>"))
    if ref:
        fig.add_vline(x=ref[0], line=dict(color=MAGENTA, dash="dot"), annotation_text=ref[1], annotation_font=dict(size=9, color=MAGENTA))
    fig.update_xaxes(title=unit)
    fig.update_yaxes(showgrid=False, automargin=True)
    return base(fig, 26 * len(x) + 90, None, legend=False)


SCORES = [("s_failure", "Public affected by failures (1-5)", 5), ("s_awareness", "Public awareness (1-5)", 5),
          ("s_involvement", "Public involvement (1-3)", 3), ("s_replication", "Ease of replication (1-5)", 5),
          ("s_operator", "Operator preparation (1-5)", 5), ("s_regulation", "Regulatory environment (1-4)", 4)]


def fig_scores(d):
    if d.empty:
        return empty()
    z = [[(r[c] / mx if r[c] == r[c] else None) for c, _, mx in SCORES] for _, r in d.iterrows()]
    txt = [[("" if r[c] != r[c] else f"{r[c]:.0f}") for c, _, _ in SCORES] for _, r in d.iterrows()]
    fig = go.Figure(go.Heatmap(z=z, x=[l for _, l, _ in SCORES], y=d["label"], zmin=0, zmax=1, xgap=3, ygap=3,
                               colorscale=[[0, "#f2fbfa"], [0.4, "#a6e1d9"], [0.7, CYAN], [1, PURPLE]], text=txt,
                               texttemplate="%{text}", textfont=dict(size=11),
                               colorbar=dict(title=dict(text="score /<br>max", font=dict(size=10)), thickness=10, len=0.5),
                               hovertemplate="%{y}<br>%{x}: <b>%{text}</b><extra></extra>"))
    fig.update_xaxes(side="top", tickangle=-25, showgrid=False)
    fig.update_yaxes(autorange="reversed", showgrid=False, automargin=True)
    fig.add_annotation(text="empty cell = not known / no answer", x=1, y=-0.02, xref="paper", yref="paper", showarrow=False,
                       xanchor="right", yanchor="top", font=dict(size=10, color=MUTED))
    return base(fig, 24 * len(d) + 170, None, legend=False)


def fig_map(d, color_by="treatment", selected=None, height=600):
    x = d.dropna(subset=["lat", "lon"])
    if x.empty:
        return empty("No IPL in this selection")
    fig = go.Figure()
    if color_by == "country":
        groups = [(c, COUNTRY_COLOR[c], x["country"] == c) for c in COUNTRY_COLOR]
    elif color_by == "scale":
        pal = dict(zip(SCHEME["scale"]["items"], [TEAL, CYAN, BLUE, PURPLE]))
        groups = [(c, pal[c], x["scale"] == c) for c in pal]
    else:
        main = x["treatment"].map(lambda t: t[0] if t else "Not specified")
        groups = [(t, TECH_COLOR.get(t, LIGHT), main == t) for t in list(TECH_COLOR) + ["Not specified"]]
    size = 10 + np.sqrt(x["flow"].fillna(1).clip(lower=1)) * 1.2
    for lab, col, mask in groups:
        s = x[mask]
        if s.empty:
            continue
        fig.add_scattergeo(lon=s["lon"], lat=s["lat"], mode="markers+text", name=f"{lab} ({len(s)})", text=s["ipl"],
                           textposition="top center", textfont=dict(size=10, color=INK),
                           marker=dict(size=size[mask].clip(upper=40), color=col, opacity=0.85, line=dict(color="#fff", width=1.2)),
                           customdata=np.c_[s["ipl"], s["label"], s["status"], s["scale"], s["treatment"].map(", ".join),
                                            s["flow"].fillna(-1)],
                           hovertemplate="<b>%{customdata[1]}</b><br>%{customdata[2]} · %{customdata[3]}<br>%{customdata[4]}"
                                         "<br>Flow: %{customdata[5]} m³/d<extra></extra>")
    if selected:
        s = x[x["ipl"] == selected]
        if len(s):
            fig.add_scattergeo(lon=s["lon"], lat=s["lat"], mode="markers", name=f"Selected: {selected}", hoverinfo="skip",
                               marker=dict(size=46, color="rgba(0,0,0,0)", line=dict(color=MAGENTA, width=3)))
    for size_, lab in [(10, "flow not known"), (10 + np.sqrt(100) * 1.2, "100 m³/d"), (min(40, 10 + np.sqrt(1000) * 1.2), "≥ 600 m³/d")]:
        fig.add_scattergeo(lon=[None], lat=[None], mode="markers", name=f"size: {lab}", legendgroup="size", hoverinfo="skip",
                           marker=dict(size=size_, color="rgba(0,0,0,0)", line=dict(color=MUTED, width=1)))
    fig.update_geos(scope="europe", projection_type="natural earth", lataxis_range=[34, 58], lonaxis_range=[-10, 30],
                    showcountries=True, countrycolor="#ffffff", showland=True, landcolor="#eef0f3", showocean=True,
                    oceancolor="#ffffff", showframe=False, showcoastlines=False, bgcolor="rgba(0,0,0,0)")
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)", clickmode="event",
                      font=dict(family=FONT, color=INK2, size=12),
                      legend=dict(orientation="h", yanchor="top", y=0.0, xanchor="left", x=0, font=dict(size=10, color=INK2),
                                  title=dict(text="Colour = " + {"treatment": "first technology", "country": "country",
                                                                 "scale": "scale"}[color_by] + ":  ", font=dict(size=10))))
    return fig


def fig_themes(th, ipls):
    """theme counts of one coded open question, only the selected IPLs"""
    codes = {k: v for k, v in th["codes"].items() if f"IPL{k}" in ipls}
    c = pd.Series([t for v in codes.values() for t in v], dtype=object).value_counts().reindex(th["themes"]).fillna(0)
    c = c.sort_values()
    n = len(codes)
    fig = go.Figure(go.Bar(y=c.index, x=c.values, orientation="h", marker=dict(color=TEAL, cornerradius=3),
                           text=[f"{int(v)} ({v / n * 100:.0f}%)" if n else "" for v in c.values], textposition="outside",
                           cliponaxis=False, textfont=dict(size=10, color=INK2),
                           hovertemplate="%{y}: <b>%{x}</b> IPLs<extra></extra>"))
    fig.update_xaxes(title=f"IPLs (of {n} coded)", dtick=1 if c.max() <= 8 else 2, range=[0, max(c.max(), 1) * 1.3])
    fig.update_yaxes(showgrid=False, automargin=True)
    return base(fig, 32 * len(c) + 80, None, legend=False)


def fig_completeness(qa, ipls):
    """share of answered questions per IPL and module (Not known / N.A. / No answer = not answered)"""
    sub = qa[qa["ipl"].isin(ipls)]
    if sub.empty:
        return empty()
    g = sub.groupby(["ipl", "module"])["missing"].apply(lambda m: 100 * (1 - m.mean())).unstack()
    g = g.reindex(sorted(g.index, key=lambda x: int(x[3:])))
    fig = go.Figure(go.Heatmap(z=g.values, x=list(g.columns), y=list(g.index), zmin=0, zmax=100, xgap=3, ygap=3,
                               colorscale=[[0, "#fbf0fa"], [0.4, "#efc6ec"], [0.6, "#a6e1d9"], [1, TEAL]],
                               text=np.round(g.values).astype(int), texttemplate="%{text}%", textfont=dict(size=10),
                               colorbar=dict(title=dict(text="% answered", font=dict(size=10)), thickness=10, len=0.6),
                               hovertemplate="%{y} · %{x}: <b>%{z:.0f}%</b> answered<extra></extra>"))
    fig.update_xaxes(side="top", showgrid=False)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return base(fig, 24 * len(g) + 120, None, legend=False)
