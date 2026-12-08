"""
SOLUCIR - interactive dashboard of the SOLUCIR pilot plants (IPLs), same structure as the literature app (app.py).

Data: data/SOLUCIR_IPL_analysis.xlsx (harmonised questionnaires, 19 IPLs) via ipl_prep.py.
The 'Literature comparison' tab reads the literature database and the official census of the literature app.

Run:  python app_solucir.py   ->  http://127.0.0.1:8051
"""
import os
import sys
from pathlib import Path

import pandas as pd
from dash import ALL, Dash, Input, Output, State, ctx, dash_table, dcc, html, no_update

sys.path.insert(0, str(Path(__file__).parent))
import figures as F  # noqa: E402
import figures_ipl as FI  # noqa: E402
import ipl_prep as ip  # noqa: E402
from ipl_prep import SCHEME, MODULES, MISSING  # noqa: E402

IPL, QA, TH = ip.load()
import framework as FW  # noqa: E402
IPL = FW.add_columns(IPL, QA)
FWQ = FW.question_table(QA)

# literature + census (comparison tab); loaded lazily so the IPL app also starts without them
_LIT = {}


def lit():
    if not _LIT:
        import data_prep as dp
        import methodology as M
        import census as C
        d, par = dp.load()
        cen, perf, _ = C.load()
        _LIT.update(dict(d=d, par=par, M=M, C=C, census=cen, perf=perf, coded=M.load_ipl()))
    return _LIT


FILTER_LABEL = {"country": "Country", "scale": "Scale", "source": "Source", "treatment": "Technology", "digital": "Digital",
                "application": "End use", "crosscut": "Data reported", "status": "Status", "trl_class": "TRL",
                "climate": "Climate", "org": "Organisation"}
FILTER_LABEL.update({b["key"]: f"{b['num']} {b['label']}" for b in FW.FRAMEWORK})


# ----------------------------------------------------------------------------
# layout helpers (same classes as the literature app)
# ----------------------------------------------------------------------------
def graph(id_, **kw):
    return dcc.Graph(id=id_, config={"displaylogo": False, "toImageButtonOptions": {"format": "png", "scale": 3}}, **kw)


def item(dim, value, sub=None):
    return html.Button(
        [html.Span(value, className="item-label"), html.Span(sub, className="item-sub") if sub else None,
         html.Span("", className="item-count", id={"type": "count", "dim": dim, "value": value})],
        id={"type": "scheme", "dim": dim, "value": value}, n_clicks=0, className=f"item item-{dim}", title=f"Filter: {value}")


NAV = {"source": "overview", "treatment": "tech", "digital": "tech", "application": "overview", "crosscut": "evidence"}
ICONS = {"source": "💧", "treatment": "🛡", "digital": "🖥", "application": "🌱"}


def column(dim):
    sc = SCHEME[dim]
    items = [item(dim, v, sc.get("sub", {}).get(v)) for v in sc["items"]]
    return html.Div([
        html.Button([html.Span(sc["letter"], className="letter"), sc["label"]], className=f"col-head head-{dim}",
                    id={"type": "nav", "tab": NAV[dim], "src": dim}, n_clicks=0, title="Open the matching view"),
        html.Div([html.Div(ICONS[dim], className="col-icon")] + items, className=f"col-body body-{dim}"),
    ], className="scheme-col")


def fw_box(key):
    b = FW.BOX[key]
    qs = b["questions"]
    return html.Div([
        html.Button([html.Span(b["num"], className="fw-num"), html.Span(b["label"], className="fw-lab"),
                     html.Span(f"{len(qs)} questions ›", className="fw-q")],
                    id={"type": "fwhead", "box": key}, n_clicks=0, className=f"fw-head fw-head-{b['group']}",
                    title="Show the questionnaire questions linked to this step"),
        html.Div([item(key, v) for v in b["items"]], className="fw-items"),
    ], className=f"fw-box fw-{b['group']}")


scheme = html.Div([
    html.Div([html.Span("Country", className="strand-head")] + [item("country", v) for v in SCHEME["country"]["items"]],
             className="strand-row"),
    html.Div([html.Button("Scale of implementation", className="config-head", id={"type": "nav", "tab": "overview", "src": "scale"},
                          n_clicks=0),
              html.Div([item("scale", v) for v in SCHEME["scale"]["items"]], className="config-items")], className="config-box"),
    html.Div("SOLUCIR first-level framework · click an item to filter, click a step title to see the questionnaire questions "
             "that describe it", className="fw-title"),
    html.Div([
        html.Div([html.Div("INPUT", className="fw-colhead"), fw_box("fw_1a"), fw_box("fw_1b")], className="fw-col"),
        html.Div("→", className="arrow"),
        html.Div([html.Div([html.Span("3", className="fw-num"), "Digitalisation"], className="fw-dighead"),
                  html.Div([item("fw_3", v) for v in FW.BOX["fw_3"]["items"]] +
                           [html.Button("9 questions ›", id={"type": "fwhead", "box": "fw_3"}, n_clicks=0,
                                        className="fw-q fw-qbtn")], className="fw-items fw-digitems"),
                  html.Div([fw_box("fw_2a"), fw_box("fw_2b"), fw_box("fw_2c"), fw_box("fw_2d")], className="fw-grid")],
                 className="fw-digital"),
        html.Div("→", className="arrow"),
        html.Div([html.Div("OUTPUT", className="fw-colhead"), fw_box("fw_4a"), fw_box("fw_4b"), fw_box("fw_4c")],
                 className="fw-col"),
    ], className="fw-row"),
    html.Div(id="fw-panel", className="fw-panel"),
    html.Button("Data reported by the IPLs (impacts & costs)", className="cc-head",
                id={"type": "nav", "tab": "fw", "src": "crosscut"}, n_clicks=0),
    html.Div([item("crosscut", v) for v in SCHEME["crosscut"]["items"]], className="cc-row"),
], className="scheme")


def dd(id_, col, ph):
    opts = sorted(IPL[col].dropna().unique())
    return dcc.Dropdown(id=id_, options=[{"label": o, "value": o} for o in opts], multi=True, placeholder=ph, className="dd")


controls = html.Div([dd("f-status", "status", "Operational status"), dd("f-trl", "trl_class", "TRL class"),
                     dd("f-climate", "climate", "Climate zone"), dd("f-org", "org", "Organisation type"),
                     dcc.Dropdown(id="f-ipl", options=[{"label": l, "value": i} for i, l in zip(IPL["ipl"], IPL["label"])],
                                  multi=True, placeholder="Select IPLs", className="dd")], className="controls")

TABS = [("overview", "Overview"), ("profile", "IPL profile"), ("modules", "Questionnaire modules (M1–M7)"),
        ("tech", "Technologies & maturity"), ("perf", "Performance & costs"), ("social", "Social, governance & risks"),
        ("open", "Open answers (themes)"), ("evidence", "Evidence map"), ("map", "Map"),
        ("fw", "Framework & questionnaire"), ("compare", "Comparison with literature"), ("data", "Data & method"), ("ai", "Ask the data (AI)")]


def card(title, body, note=None, cls=""):
    return html.Div([html.Div([html.H3(title), html.P(note, className="note") if note else None], className="card-head"), body],
                    className="card " + cls)


def kpi(v, lab):
    return html.Div([html.Div(str(v), className="kpi-v"), html.Div(lab, className="kpi-l")], className="kpi")


def nt(fig):
    fig.update_layout(title=None, margin=dict(t=16))
    return fig


QOPTS = [{"label": f"{q} · {t[:90]}", "value": q} for q, t, ty in
         QA[["qid", "question", "type"]].drop_duplicates().itertuples(index=False) if not ty.startswith("Open")]


def tab_content(tab):
    if tab == "fw":
        return fw_tab()
    if tab == "ai":
        return AI.layout("ipl")
    if tab == "overview":
        return html.Div([
            html.Div(id="kpis", className="kpis"),
            html.Div([card("IPLs by scale and country", graph("g-scale")), card("Operational status", graph("g-status"))], className="grid2"),
            html.Div([card("a · Water sources (Q.12)", graph("g-src")), card("b · Technologies", graph("g-tech"))], className="grid2"),
            html.Div([card("TRL (Q.26)", graph("g-trl")), card("Recovered resources (Q.34)", graph("g-res"))], className="grid2"),
            html.Div([card("d · End uses of the recovered water (Q.36)", graph("g-end")),
                      card("Share of treated water actually reused (Q.35a)", graph("g-share"))], className="grid2"),
            card("Key findings per IPL", html.Div(id="ov-texts", className="ipl-texts"),
                 "Short analysis of each plant (sheet IPL TEXTS of the workbook)."),
        ])
    if tab == "profile":
        return html.Div([
            html.Div([html.Label("IPL"), dcc.Dropdown(id="pr-ipl", options=[{"label": l, "value": i} for i, l in zip(IPL["ipl"], IPL["label"])],
                                                      value=IPL["ipl"].iloc[0], clearable=False, className="dd wide"),
                      dcc.Checklist(id="pr-miss", options=[{"label": " hide 'Not known / No answer'", "value": "hide"}],
                                    value=["hide"], className="chk")], className="local card"),
            html.Div(id="pr-head"),
            html.Div(id="pr-body"),
        ])
    if tab == "modules":
        return html.Div([
            html.Div([html.Label("Module"), dcc.Dropdown(id="mo-mod", options=[{"label": v, "value": k} for k, v in MODULES.items()],
                                                         value="M2", clearable=False, className="dd wide"),
                      html.Label("or one question"), dcc.Dropdown(id="mo-q", options=QOPTS, placeholder="any closed / multi-choice question",
                                                                  className="dd wide")], className="local card"),
            card("Answers to the closed and multi-choice questions", html.Div(id="mo-grid", className="grid2"),
                 "Counts of IPLs (selection). Grey = Not known / Not applicable / No answer, kept separate and never counted as 0. "
                 "Multi-choice: an IPL can give several answers."),
            card("Completeness of the questionnaires", graph("g-compl"), "% of questions answered per IPL and module."),
        ])
    if tab == "tech":
        return html.Div([
            card("Technologies used by each IPL", graph("g-techmat"), "From the treatment description (Q.8, Q.15) - sheet EVIDENCE DATA."),
            html.Div([card("TRL vs SRL", graph("g-trlsrl"), "Technology and system readiness (Q.26, Q.44)."),
                      card("c · Digital support", graph("g-digmat"),
                           "Coded from Q.28b (digital sensors) and Q.30 (optimisation / control tools).")], className="grid2"),
            html.Div([card("Type of treatment (Q.15)", graph("g-q15")), card("Type of collection (Q.14)", graph("g-q14"))], className="grid2"),
        ])
    if tab == "perf":
        return html.Div([
            html.Div(id="pf-kpis", className="kpis"),
            card("Removal efficiencies per IPL", graph("g-rem"),
                 "Q.19-Q.23 (ranges: midpoint). Dotted lines = median removal of small plants < 2,000 PE in Europe "
                 "(literature review, report Table 8)."),
            html.Div([card("CAPEX vs flow", graph("g-capex")), card("OPEX (€/year)", graph("g-opex"))], className="grid2"),
            html.Div([card("Specific energy (kWh/m³)", graph("g-energy"), "Dotted line = membrane greywater treatment in the literature."),
                      card("Flow (m³/d)", graph("g-flow"))], className="grid2"),
        ])
    if tab == "social":
        return html.Div([
            card("Scores given by the IPL leaders", graph("g-scores"), "Questions marked * in the questionnaire (M4, M5)."),
            html.Div([card("Main challenge addressed (Q.64)", graph("g-q64")), card("Water security improved? (Q.52)", graph("g-q52"))],
                     className="grid2"),
            html.Div([card("Risk assessment conducted (Q.65)", graph("g-q65")), card("Risks reduced vs conventional (Q.66)", graph("g-q66"))],
                     className="grid2"),
            html.Div([card("Primary users (Q.51)", graph("g-q51")), card("Compliance with standards (Q.38)", graph("g-q38"))], className="grid2"),
        ])
    if tab == "open":
        opts = [{"label": f"{q} · {v['name']}", "value": q} for q, v in TH.items()]
        return html.Div([
            html.Div([html.Label("Open question"), dcc.Dropdown(id="op-q", options=opts, value=opts[0]["value"] if opts else None,
                                                                clearable=False, className="dd wide")], className="local card"),
            html.Div([card("Themes", graph("g-themes"), "Analyst coding of the open answers (an answer can have several themes)."),
                      card("Summary", html.Div(id="op-analysis", className="answer"))], className="grid2"),
            card("Themes per IPL", html.Div(id="op-table")),
        ])
    if tab == "evidence":
        return html.Div([
            card("Evidence map: which IPLs report which outcomes", graph("g-evmat"),
                 "1 = the questionnaire contains usable evidence (sheet EVIDENCE DATA). Columns = outcomes, rows = IPLs."),
            html.Div([card("Data reported (cross-cutting)", graph("g-cc")), card("Completeness by module", graph("g-compl2"))], className="grid2"),
        ])
    if tab == "map":
        return html.Div([
            card("Where the SOLUCIR IPLs are", html.Div([
                html.Div([html.Label("Colour by"), dcc.RadioItems(id="mp-col", options=[{"label": " technology", "value": "treatment"},
                                                                                       {"label": " country", "value": "country"},
                                                                                       {"label": " scale", "value": "scale"}],
                                                                   value="treatment", inline=True, className="chk")], className="local"),
                html.Div(id="mp-detail", className="cen-detail"),
                graph("g-map")]), "Approximate locations (GPS of Q.9 when given, otherwise the town). Click an IPL for its summary."),
            dcc.Store(id="mp-sel"),
        ])
    if tab == "compare":
        return html.Div([
            html.Div([html.Label("Literature"),
                      dcc.Dropdown(id="cp-strand", options=[{"label": s_, "value": s_} for s_ in
                                                            ["Water reuse", "Wastewater treatment", "Drinking water supply"]],
                                   value=["Water reuse", "Wastewater treatment"], multi=True, className="dd wide"),
                      dcc.Checklist(id="cp-opt", options=[{"label": " primary studies only", "value": "prim"},
                                                         {"label": " Europe only", "value": "eu"}], value=["prim"],
                                    inline=True, className="chk")], className="local card"),
            html.Div(id="cp-kpis", className="kpis"),
            html.Div([card("Type of water treated", graph("g-cp-water")), card("Scale of implementation", graph("g-cp-scale"))], className="grid2"),
            html.Div([card("Operational status", graph("g-cp-status")), card("Technology readiness level", graph("g-cp-trl"))], className="grid2"),
            html.Div([card("Use of the recovered water", graph("g-cp-use")), card("Economic and energy data reported", graph("g-cp-report"))],
                     className="grid2"),
            html.Div([card("Removal: IPLs vs literature", graph("g-cp-rem"), "Median; one value per case / IPL."),
                      card("Removal: IPLs vs official census (UWWTD plants by size)", graph("g-cp-census"),
                           "Bars = European plants by size class (official census); markers = medians of the IPLs and of the literature.")],
                     className="grid2"),
        ])
    if tab == "data":
        n_q = QA["qid"].nunique()
        return html.Div([
            html.Div([kpi(len(IPL), "IPLs (questionnaires received)"), kpi(n_q, "questions"), kpi(len(QA), "answers"),
                      kpi(f"{(1 - QA['missing'].mean()) * 100:.0f}%", "answered"), kpi(len(TH), "open questions coded")],
                     className="kpis"),
            card("Method", dcc.Markdown(
                "- **Source**: SOLUCIR questionnaire (7 modules, M1-M7), FINAL ANSWER column; where empty, the correction of the IPL "
                "leader, then the project deliverables. Module M5 was completed through interviews.\n"
                "- **Harmonisation**: terms of the report glossary, otherwise the questionnaire dropdown; ranges -> midpoint for quantities, "
                "lower value for scales (TRL, SRL, scores); every change is logged in the CHANGES sheet of the workbook.\n"
                "- **Missing values**: 'Not known', 'Not applicable', 'No answer' are separate categories, never 0.\n"
                "- **Coding for the dashboard**: technologies from the treatment description (EVIDENCE DATA); digital support from Q.28b / "
                "Q.30; end uses from Q.36 / Q.16 / Q.34; open answers coded into themes by the analyst (OPEN ANSWERS).\n"
                f"- **File**: `data/{ip.FILE.name}` (19 of 24 IPLs; missing: IPL3, IPL20-IPL23).")),
            card("All answers (selection)", html.Div([html.Button("Download CSV", id="dl-btn", className="btn ghost"),
                                                      dcc.Download(id="dl"), html.Div(id="dt-wrap")])),
        ])
    return html.Div()


# ----------------------------------------------------------------------------
app = Dash(__name__, title="SOLUCIR · pilot plants explorer", suppress_callback_exceptions=True,
           external_stylesheets=["https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&"
                                 "family=Source+Serif+4:opsz,wght@8..60,500;8..60,600&display=swap"])
server = app.server

import chat_ai as AI  # noqa: E402
import knowledge as K  # noqa: E402
_AI = {}


def ai_index():
    if "i" not in _AI:
        _AI["i"] = K.build_ipl(IPL, QA, TH)
    return _AI["i"]


AI.register(app, ai_index, "Pilot plants (IPLs) explorer", "ipl")

app.layout = html.Div([
    dcc.Store(id="filters", data={}),
    dcc.Store(id="ai-store", data=[], storage_type="session"),
    html.Header([html.Div([html.H1("SOLUCIR · Pilot plants (IPLs) explorer"),
                           html.P(f"Harmonised questionnaires · {len(IPL)} IPLs in {IPL['country'].nunique()} countries · "
                                  f"{QA['qid'].nunique()} questions in 7 modules")]),
                 html.Div(id="status", className="status")], className="top"),
    html.Div([scheme, html.Div([html.Div(id="chips", className="chips"),
                                html.Button("Clear selection", id="clear", n_clicks=0, className="btn ghost")], className="chip-row")],
             className="scheme-wrap"),
    controls,
    dcc.Tabs(id="tabs", value="overview", className="tabs",
             children=[dcc.Tab(label=l, value=v, className="tab", selected_className="tab-sel") for v, l in TABS]),
    html.Div(id="tab-body", className="body"),
    html.Footer("SOLUCIR IPL questionnaires · harmonised answers (MASTER) · see the Data & method tab.", className="foot"),
], className="page")


@app.callback(Output("filters", "data"), Input({"type": "scheme", "dim": ALL, "value": ALL}, "n_clicks"),
              Input({"type": "chip", "dim": ALL, "value": ALL}, "n_clicks"), Input("clear", "n_clicks"),
              State("filters", "data"), prevent_initial_call=True)
def update_filters(_s, _c, _clr, store):
    store = dict(store or {})
    trig = ctx.triggered_id
    if trig is None:
        return no_update
    if trig == "clear":
        return {}
    if not ctx.triggered[0]["value"]:
        return no_update
    dim, val = trig["dim"], trig["value"]
    vals = set(store.get(dim, []))
    vals.symmetric_difference_update({val}) if trig["type"] == "scheme" else vals.discard(val)
    if vals:
        store[dim] = sorted(vals)
    else:
        store.pop(dim, None)
    return store


@app.callback(Output("tabs", "value"), Input({"type": "nav", "tab": ALL, "src": ALL}, "n_clicks"), prevent_initial_call=True)
def navigate(_):
    trig = ctx.triggered_id
    if not trig or not ctx.triggered[0]["value"]:
        return no_update
    return trig["tab"]


@app.callback(Output("tab-body", "children"), Input("tabs", "value"))
def render_tab(tab):
    return tab_content(tab)


FILTER_INPUTS = [Input("filters", "data"), Input("f-status", "value"), Input("f-trl", "value"), Input("f-climate", "value"),
                 Input("f-org", "value"), Input("f-ipl", "value")]


def filtered(store, status, trl, climate, org, ipls):
    f = dict(store or {})
    for col, v in (("status", status), ("trl_class", trl), ("climate", climate), ("org", org), ("ipl", ipls)):
        if v:
            f[col] = v
    return ip.apply_filters(IPL, f)


@app.callback(Output({"type": "scheme", "dim": ALL, "value": ALL}, "className"),
              Output({"type": "count", "dim": ALL, "value": ALL}, "children"),
              Output("chips", "children"), Output("status", "children"), *FILTER_INPUTS)
def scheme_state(store, *rest):
    d = filtered(store, *rest)
    store = store or {}
    classes, nums = [], []
    for o in ctx.outputs_list[0]:
        dim, val = o["id"]["dim"], o["id"]["value"]
        col = d[dim]
        n = int(col.map(lambda v: val in v).sum()) if isinstance(IPL[dim].iloc[0], list) else int((col == val).sum())
        classes.append(f"item item-{dim}" + (" active" if val in store.get(dim, []) else "") + (" zero" if n == 0 else ""))
        nums.append(str(n))
    chips = [html.Button([html.Span(FILTER_LABEL.get(dim, dim) + ": ", className="chip-dim"), v, " ×"],
                         id={"type": "chip", "dim": dim, "value": v}, n_clicks=0, className="chip")
             for dim, vals in store.items() for v in vals]
    if not chips:
        chips = [html.Span("Click any box in the scheme to filter all views. Click a section title to open its view.", className="hint")]
    return classes, nums, chips, [html.B(f"{len(d)}"), f" of {len(IPL)} IPLs selected"]


# ---- overview
@app.callback(Output("kpis", "children"), Output("g-scale", "figure"), Output("g-status", "figure"), Output("g-src", "figure"),
              Output("g-tech", "figure"), Output("g-trl", "figure"), Output("g-res", "figure"), Output("g-end", "figure"),
              Output("g-share", "figure"), Output("ov-texts", "children"), *FILTER_INPUTS)
def overview(*a):
    d = filtered(*a)
    if d.empty:
        e = F.empty()
        return [kpi(0, "IPLs")], e, e, e, e, e, e, e, e, ""
    n = len(d)
    k = [kpi(n, "IPLs"), kpi(d["country"].nunique(), "countries"),
         kpi(f"{(d['trl'] >= 7).sum()} of {d['trl'].notna().sum()}", "at TRL 7-9"),
         kpi(f"{(d['reuse_share'] == '75-100%').sum()}", "reuse 75-100% of the water"),
         kpi(f"{d['flow'].sum():,.0f} m³/d", f"total flow ({d['flow'].notna().sum()} IPLs)")]
    texts = [html.Div([html.B(r.label), html.Span(f" · {r.country} · {r.status} · TRL {r.trl:.0f}" if r.trl == r.trl else f" · {r.country}"),
                       html.P(r.analysis)], className="ipl-text") for r in d.itertuples()]
    return (k, nt(FI.fig_country_stack(d, "scale", SCHEME["scale"]["items"])),
            nt(FI.fig_counts(d["status"].value_counts(), n)),
            nt(FI.fig_counts(FI.list_counts(d, "source"), n, SCHEME["source"]["items"])),
            nt(FI.fig_counts(FI.list_counts(d, "treatment"), n, SCHEME["treatment"]["items"], color=F.PURPLE)),
            nt(FI.fig_country_stack(d.assign(trl_s=d["trl"].map(lambda v: "Not known" if v != v else f"TRL {v:.0f}")), "trl_s")),
            nt(FI.fig_counts(FI.list_counts(d, "resources"), n, color=F.CYAN)),
            nt(FI.fig_counts(FI.list_counts(d, "end_use"), n, color=F.CYAN)),
            nt(FI.fig_counts(d["reuse_share"].replace("", "No answer").value_counts(),
                             n, ["< 25%", "25-50%", "50-75%", "75-100%"], horizontal=False)),
            texts)


# ---- profile
@app.callback(Output("pr-head", "children"), Output("pr-body", "children"), Input("pr-ipl", "value"), Input("pr-miss", "value"))
def profile(ipl, hide):
    r = IPL[IPL["ipl"] == ipl]
    if r.empty:
        return "", ""
    r = r.iloc[0]
    fmt = lambda v, u="": "n.a." if v != v else f"{v:,.0f}{u}"
    chips = [("Country", r.country), ("Scale", r.scale), ("Status", r.status), ("TRL", fmt(r.trl)), ("SRL", fmt(r.srl)),
             ("Flow", fmt(r.flow, " m³/d")), ("CAPEX", "€ " + fmt(r.capex) if r.capex == r.capex else "n.a."),
             ("OPEX", "€ " + fmt(r.opex) + "/y" if r.opex == r.opex else "n.a."),
             ("Technologies", ", ".join(r.treatment) or "n.a.")]
    head = card(f"{r.label} · {r.partner}", html.Div([
        html.Div([html.Span([html.Small(k), html.Strong(v)], className="cen-chip") for k, v in chips], className="cen-detail-in"),
        html.P(r.analysis, className="pr-analysis"),
        html.Details([html.Summary("Short description (Q.8)"), html.P(r.description)]),
        html.P([html.B("Removal: "), " · ".join(f"{lab} {r[c]:.0f}%" for c, lab in [("rem_bod", "BOD/COD"), ("rem_tss", "TSS"),
                                                                                       ("rem_n", "N"), ("rem_p", "P")] if r[c] == r[c]) or "not reported"]),
        html.P([html.B("Note on numbers: "), r.num_notes]) if r.num_notes else None]))
    sub = QA[QA["ipl"] == ipl]
    if hide:
        sub = sub[~sub["missing"]]
    blocks = []
    for mod, lab in MODULES.items():
        m = sub[sub["module"] == mod]
        if m.empty:
            continue
        blocks.append(html.Details([html.Summary(f"{lab} ({len(m)} answers)"),
                                    dash_table.DataTable(columns=[{"name": "Q", "id": "qid"}, {"name": "Question", "id": "question"},
                                                                  {"name": "Answer", "id": "answer"}],
                                                         data=m[["qid", "question", "answer"]].to_dict("records"),
                                                         style_cell={"fontFamily": F.FONT, "fontSize": 12, "textAlign": "left",
                                                                     "whiteSpace": "normal", "height": "auto", "padding": "5px 8px",
                                                                     "maxWidth": 520, "border": "1px solid #e6e9ed"},
                                                         style_header={"backgroundColor": "#f2f2f2", "fontWeight": 600},
                                                         style_cell_conditional=[{"if": {"column_id": "qid"}, "width": "60px"},
                                                                                 {"if": {"column_id": "question"}, "width": "38%"}])],
                                   open=(mod in ("M1", "M2")), className="pr-mod"))
    return head, card("Questionnaire answers", html.Div(blocks))


# ---- modules
@app.callback(Output("mo-grid", "children"), Output("g-compl", "figure"), Input("mo-mod", "value"), Input("mo-q", "value"), *FILTER_INPUTS)
def modules(mod, q, *a):
    d = filtered(*a)
    ipls = list(d["ipl"])
    qs = QA[["qid", "question", "type", "module"]].drop_duplicates()
    qs = qs[qs["qid"] == q] if q else qs[(qs["module"] == mod) & ~qs["type"].str.startswith("Open")]
    out = []
    for r in qs.itertuples():
        c = ip.answer_counts(QA, r.qid, ipls)
        out.append(card(f"{r.qid} · {r.question[:110]}", graph(f"g-mq-{r.qid}", figure=nt(FI.fig_counts(c, len(ipls)))), r.type))
    if not out:
        out = [html.P("No closed / multi-choice question in this module (open answers: see the Open answers tab).")]
    return out, nt(FI.fig_completeness(QA, ipls))


# ---- technologies
@app.callback(Output("g-techmat", "figure"), Output("g-trlsrl", "figure"), Output("g-digmat", "figure"), Output("g-q15", "figure"),
              Output("g-q14", "figure"), *FILTER_INPUTS)
def tech(*a):
    d = filtered(*a)
    ipls = list(d["ipl"])
    return (nt(FI.fig_matrix(d, "treatment", SCHEME["treatment"]["items"], color=F.PURPLE)), nt(FI.fig_trl_srl(d)),
            nt(FI.fig_matrix(d, "digital", SCHEME["digital"]["items"], color=F.MAGENTA)),
            nt(FI.fig_counts(ip.answer_counts(QA, "Q.15", ipls), len(ipls))),
            nt(FI.fig_counts(ip.answer_counts(QA, "Q.14", ipls), len(ipls), color=F.CYAN)))


# ---- performance
LIT_REM = [(92, "BOD5 92%"), (81, "P 81%"), (45, "N 45%")]


@app.callback(Output("pf-kpis", "children"), Output("g-rem", "figure"), Output("g-capex", "figure"), Output("g-opex", "figure"),
              Output("g-energy", "figure"), Output("g-flow", "figure"), *FILTER_INPUTS)
def perf(*a):
    d = filtered(*a)
    med = lambda c: f"{d[c].median():.0f}%" if d[c].notna().any() else "-"
    k = [kpi(med("rem_bod"), f"median BOD/COD removal ({d['rem_bod'].notna().sum()} IPLs)"),
         kpi(med("rem_n"), f"median N removal ({d['rem_n'].notna().sum()})"),
         kpi(med("rem_p"), f"median P removal ({d['rem_p'].notna().sum()})"),
         kpi(f"{d['capex'].notna().sum()} / {len(d)}", "IPLs with CAPEX"), kpi(f"{d['opex'].notna().sum()} / {len(d)}", "IPLs with OPEX")]
    return (k, nt(FI.fig_removal(d, LIT_REM)), nt(FI.fig_capex_flow(d)), nt(FI.fig_value_bars(d, "opex", "€/year", F.BLUE)),
            nt(FI.fig_value_bars(d, "spec_energy", "kWh/m³", F.PURPLE, ",.2f", ref=(1.7, "literature 1.7"))),
            nt(FI.fig_value_bars(d, "flow", "m³/d", F.CYAN, ",.1f")))


# ---- social, governance, risks
@app.callback(Output("g-scores", "figure"), Output("g-q64", "figure"), Output("g-q52", "figure"), Output("g-q65", "figure"),
              Output("g-q66", "figure"), Output("g-q51", "figure"), Output("g-q38", "figure"), *FILTER_INPUTS)
def social(*a):
    d = filtered(*a)
    ipls, n = list(d["ipl"]), len(d)
    q = lambda qid, items=None, col=F.TEAL: nt(FI.fig_counts(ip.answer_counts(QA, qid, ipls), n, items, color=col))
    return (nt(FI.fig_scores(d)), q("Q.64"), q("Q.52", ["Strongly", "Moderately", "Slightly", "No"], F.CYAN), q("Q.65", ["Yes", "No"], F.PURPLE),
            q("Q.66", None, F.PURPLE), q("Q.51", None, F.BLUE), q("Q.38", ["Yes", "No"], F.TEAL))


# ---- open answers
@app.callback(Output("g-themes", "figure"), Output("op-analysis", "children"), Output("op-table", "children"), Input("op-q", "value"),
              *FILTER_INPUTS)
def open_answers(q, *a):
    if not q or q not in TH:
        return F.empty(), "", ""
    d = filtered(*a)
    ipls = set(d["ipl"])
    th = TH[q]
    rows = []
    for r in d.itertuples():
        ans = QA[(QA["ipl"] == r.ipl) & (QA["qid"] == q)]["answer"]
        rows.append({"IPL": r.label, "Themes": "; ".join(th["codes"].get(str(r.num), [])) or "-",
                     "Answer": (ans.iloc[0] if len(ans) else "")[:400]})
    tbl = dash_table.DataTable(columns=[{"name": c, "id": c} for c in ["IPL", "Themes", "Answer"]], data=rows, page_size=20,
                               style_cell={"fontFamily": F.FONT, "fontSize": 12, "textAlign": "left", "whiteSpace": "normal",
                                           "height": "auto", "padding": "5px 8px", "maxWidth": 600, "border": "1px solid #e6e9ed"},
                               style_header={"backgroundColor": "#f2f2f2", "fontWeight": 600})
    return nt(FI.fig_themes(th, ipls)), dcc.Markdown(th.get("analysis") or "-"), tbl


# ---- evidence
@app.callback(Output("g-evmat", "figure"), Output("g-cc", "figure"), Output("g-compl2", "figure"), *FILTER_INPUTS)
def evidence(*a):
    d = filtered(*a)
    items = ip.OUTCOMES
    short = [o.split(" (")[0] for o in items]
    dd_ = d.assign(ev=d["evidence"].map(lambda x: [o.split(" (")[0] for o in x]))
    return (nt(FI.fig_matrix(dd_, "ev", short, color=F.TEAL, height=26 * len(d) + 220)),
            nt(FI.fig_counts(FI.list_counts(d, "crosscut"), len(d), SCHEME["crosscut"]["items"], color=F.BLUE)),
            nt(FI.fig_completeness(QA, list(d["ipl"]))))


# ---- map
@app.callback(Output("mp-sel", "data"), Input("g-map", "clickData"), State("mp-sel", "data"), prevent_initial_call=True)
def map_select(click, cur):
    try:
        ipl = click["points"][0]["customdata"][0]
    except (TypeError, KeyError, IndexError):
        return no_update
    return None if ipl == cur else ipl


@app.callback(Output("g-map", "figure"), Output("mp-detail", "children"), Input("mp-col", "value"), Input("mp-sel", "data"), *FILTER_INPUTS)
def ipl_map(color_by, sel, *a):
    d = filtered(*a)
    det = html.Span("Tip: click an IPL on the map to see its summary.", className="cen-tip")
    if sel and sel in set(IPL["ipl"]):
        r = IPL[IPL["ipl"] == sel].iloc[0]
        det = html.Div([html.B(r.label), html.Span(f" · {r.partner} · {r.status} · {r.scale}", className="cen-basis"),
                        html.Span([html.Small("Technologies"), html.Strong(", ".join(r.treatment) or "n.a.")], className="cen-chip"),
                        html.Span([html.Small("TRL"), html.Strong("n.a." if r.trl != r.trl else f"{r.trl:.0f}")], className="cen-chip"),
                        html.Span([html.Small("Flow"), html.Strong("n.a." if r.flow != r.flow else f"{r.flow:,.1f} m³/d")], className="cen-chip"),
                        html.P(r.analysis, style={"flexBasis": "100%", "margin": "6px 0 0"})], className="cen-detail-in")
    return FI.fig_map(d, color_by or "treatment", sel), det


# ---- comparison with the literature
@app.callback(Output("cp-kpis", "children"), *[Output(f"g-cp-{k}", "figure") for k in ["water", "scale", "status", "trl", "use", "report"]],
              Output("g-cp-rem", "figure"), Output("g-cp-census", "figure"), Input("cp-strand", "value"), Input("cp-opt", "value"),
              *FILTER_INPUTS)
def compare(strands, opt, *a):
    L = lit()
    M, d_ipl = L["M"], filtered(*a)
    coded = L["coded"]
    coded = coded[coded["IPL"].isin(d_ipl["ipl"])]
    d = L["d"]
    if strands:
        d = d[d["strand"].isin(strands)]
    if "prim" in (opt or []):
        d = d[d["study_type"] != "Review"]
    if "eu" in (opt or []):
        d = d[d["region"] == "Europe"]
    lab = f"Literature ({len(d)} cases)"
    figs = [nt(F.fig_ipl_compare(M.ipl_rows(coded, d, b), lab)) for b in ["water", "scale", "status", "trl", "use", "report"]]
    rem = M.ipl_removal(coded, L["par"], d)
    k = [kpi(len(coded), "IPLs compared"), kpi(len(d), "literature cases"), kpi(d["study_id"].nunique(), "literature studies"),
         kpi(f"{(pd.to_numeric(coded['TRL'], errors='coerce') >= 7).mean() * 100:.0f}%" if len(coded) else "-", "IPLs at TRL 7-9"),
         kpi(f"{(d['trl'] >= 7).sum() / max(d['trl'].notna().sum(), 1) * 100:.0f}%", "literature at TRL 7-9")]
    return (k, *figs, nt(F.fig_ipl_removal(rem)), nt(F.fig_perf_by_size(L["perf"], rem)))


# ---- data
@app.callback(Output("dt-wrap", "children"), *FILTER_INPUTS)
def data_table(*a):
    d = filtered(*a)
    t = QA[QA["ipl"].isin(d["ipl"])]
    return dash_table.DataTable(columns=[{"name": c, "id": c} for c in ["ipl", "module", "qid", "question", "answer"]],
                                data=t[["ipl", "module", "qid", "question", "answer"]].to_dict("records"), page_size=25,
                                filter_action="native", sort_action="native",
                                style_cell={"fontFamily": F.FONT, "fontSize": 12, "textAlign": "left", "whiteSpace": "normal",
                                            "height": "auto", "padding": "5px 8px", "maxWidth": 520, "border": "1px solid #e6e9ed"},
                                style_header={"backgroundColor": "#f2f2f2", "fontWeight": 600})


@app.callback(Output("dl", "data"), Input("dl-btn", "n_clicks"), *[State(i.component_id, i.component_property) for i in FILTER_INPUTS],
              prevent_initial_call=True)
def download(_, *a):
    d = filtered(*a)
    return dcc.send_data_frame(QA[QA["ipl"].isin(d["ipl"])].to_csv, "solucir_ipl_answers.csv", index=False)



# ---------------------------------------------------------------------------- framework <-> questionnaire
FW_STEPS = [
    ("1 · Framework", "The first-level framework (input → water / biomass / device / sludge treatment → digitalisation → "
                      "water, solid and sludge output) defines the steps of every IPL."),
    ("2 · Questionnaire design", "Each step of the framework is described by a set of questions (characterisation); the "
                                 "questions are grouped in the seven modules M1–M7. Impacts and costs of all steps are "
                                 "asked in M4–M7."),
    ("3 · Answers", "The IPL leaders answer the questionnaire (pre-filled from the deliverables and validated in interviews); "
                    "answers are harmonised in one master table."),
    ("4 · Coding", "The answers of the 'filter' questions are coded into the items of each step (e.g. Q.12 → input type, "
                   "Q.15 → water treatment, Q.36 → water output)."),
    ("5 · App", "The coded items become the boxes of the app scheme: clicking a box filters every view; clicking a step "
                "shows its questions and how many IPLs answered them."),
]


def fw_question_rows(key, ipls):
    t = FW.question_table(QA, ipls)
    if key != "all":
        b = FW.BOX[key]
        t = t[t["num"] == b["num"]]
    return t


@app.callback(Output("fw-panel", "children"), Input({"type": "fwhead", "box": ALL}, "n_clicks"), *FILTER_INPUTS,
              prevent_initial_call=True)
def fw_panel(_n, store, *rest):
    trig = ctx.triggered_id
    if not isinstance(trig, dict) or not ctx.triggered[0]["value"]:
        return no_update
    b = FW.BOX[trig["box"]]
    d = filtered(store, *rest)
    t = fw_question_rows(trig["box"], list(d["ipl"]))
    counts = d[b["key"]].explode().dropna().value_counts()
    return html.Div([
        html.Div([html.B(f"{b['num']} · {b['label']}"), html.Span(f" · {len(d)} IPLs selected", className="note")]),
        html.P(["Characterisation: ", b["char"]], className="note"),
        html.P(["Items coded from ", html.B(", ".join(b["code_from"])), ": " +
                (", ".join(f"{k} ({v})" for k, v in counts.items()) or "none of the selected IPLs")], className="note"),
        dash_table.DataTable(
            columns=[{"name": n, "id": c} for c, n in [("qid", "Question"), ("module", "Module"), ("question", "Text"),
                                                      ("role", "Use in the app"), ("ans", "IPLs answered")]],
            data=[dict(r, ans=f"{r['answered']} / {r['n']}") for r in t.to_dict("records")],
            style_cell={"fontFamily": F.FONT, "fontSize": 12, "textAlign": "left", "padding": "5px 8px",
                        "whiteSpace": "normal", "height": "auto", "maxWidth": 520, "border": "1px solid #e6e9ed"},
            style_header={"backgroundColor": "#f3f5f7", "fontWeight": 600},
            style_data_conditional=[{"if": {"filter_query": "{role} contains 'filter'"}, "fontWeight": 600}]),
    ], className="card")


def fw_tab():
    t = FWQ.copy()
    t["mod"] = t["module"].astype(str).str[:2]
    order = [f"{b['num']} {b['label']}" for b in FW.FRAMEWORK] + [f"Impacts & costs · {c[0]}" for c in FW.CROSSCUT]
    mat = t.pivot_table(index="box", columns="mod", values="qid", aggfunc="count", fill_value=0).reindex(order).fillna(0)
    mat = mat.reindex(columns=[m for m in ["M1", "M2", "M3", "M4", "M5", "M6", "M7"] if m in mat.columns])
    import plotly.graph_objects as go
    fig = go.Figure(go.Heatmap(z=mat.values, x=list(mat.columns), y=list(mat.index), text=mat.values.astype(int),
                               texttemplate="%{text}", xgap=2, ygap=2, showscale=False,
                               colorscale=[[0, "#f7f8fa"], [0.01, "#d6f2ef"], [0.5, "#21A0C3"], [1, "#4479BF"]],
                               hovertemplate="%{y}<br>%{x}: %{z} questions<extra></extra>"))
    fig.update_layout(font=dict(family=F.FONT, size=12), height=560, margin=dict(l=10, r=10, t=10, b=10),
                      plot_bgcolor="white", paper_bgcolor="white")
    fig.update_yaxes(autorange="reversed")
    cov = []
    for b in FW.FRAMEWORK:
        cov.append({"step": f"{b['num']} {b['label']}", "n_q": len(b["questions"]), "filter_q": ", ".join(b["code_from"]),
                    **{r["ipl"]: ", ".join(r[b["key"]]) or "–" for _, r in IPL.iterrows()}})
    return html.Div([
        card("How the app and the questionnaire are connected", html.Div(
            [html.Div([html.B(a), html.P(x)], className="gm-def") for a, x in FW_STEPS], className="gm-defs")),
        html.Div([card("Framework steps × questionnaire modules", graph("fw-heat", figure=fig),
                       "Number of questions of each module that describe each step of the framework."),
                  card("Questions linked to each step", dash_table.DataTable(
                      columns=[{"name": n, "id": c} for c, n in [("box", "Step"), ("qid", "Question"), ("module", "Module"),
                                                                ("question", "Text"), ("role", "Use in the app"),
                                                                ("ans", "IPLs answered")]],
                      data=[dict(r, ans=f"{r['answered']} / {r['n']}") for r in FWQ.to_dict("records")],
                      page_size=14, filter_action="native", sort_action="native",
                      style_table={"overflowX": "auto"},
                      style_cell={"fontFamily": F.FONT, "fontSize": 12, "textAlign": "left", "padding": "5px 8px",
                                  "whiteSpace": "normal", "height": "auto", "maxWidth": 360, "border": "1px solid #e6e9ed"},
                      style_header={"backgroundColor": "#f3f5f7", "fontWeight": 600}))], className="grid2"),
        card("Items coded for each IPL (from the questionnaire answers)", dash_table.DataTable(
            columns=[{"name": "Step", "id": "step"}, {"name": "Filter questions", "id": "filter_q"}] +
                    [{"name": i, "id": i} for i in IPL["ipl"]],
            data=cov, style_table={"overflowX": "auto"}, fixed_columns={"headers": True, "data": 1},
            style_cell={"fontFamily": F.FONT, "fontSize": 11, "textAlign": "left", "padding": "4px 6px",
                        "whiteSpace": "normal", "height": "auto", "minWidth": 110, "maxWidth": 180,
                        "border": "1px solid #e6e9ed"},
            style_header={"backgroundColor": "#f3f5f7", "fontWeight": 600})),
    ])

if __name__ == "__main__":
    app.run(debug=False, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8051)))
