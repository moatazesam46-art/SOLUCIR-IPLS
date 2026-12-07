"""
SOLUCIR dashboard - official census of decentralised wastewater systems in Europe (country level).

Source file: data/Decentralised_WWT_Europe_results.xlsx (EEA UWWTD Waterbase 2022-23 13th call, Eurostat env_ww_con 2024,
national registers, LeAF 2006). Sheets used: Maps_data (the six maps of the report), IAS_agglomerations, Small_plants_UWWTD,
Water_reuse, Performance_by_size.  Values are read as they are in the file (no recalculation).

The census is compared with the literature cases of the current dashboard selection (cases per country).
"""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
FILE = HERE / "data" / "Decentralised_WWT_Europe_results.xlsx"

ISO2_3 = {"AT": "AUT", "BE": "BEL", "BG": "BGR", "HR": "HRV", "CY": "CYP", "CZ": "CZE", "DK": "DNK", "EE": "EST", "FI": "FIN",
          "FR": "FRA", "DE": "DEU", "EL": "GRC", "GR": "GRC", "HU": "HUN", "IS": "ISL", "IE": "IRL", "IT": "ITA", "LV": "LVA",
          "LT": "LTU", "LU": "LUX", "MT": "MLT", "NL": "NLD", "NO": "NOR", "PL": "POL", "PT": "PRT", "RO": "ROU", "SK": "SVK",
          "SI": "SVN", "ES": "ESP", "SE": "SWE", "CH": "CHE", "UK": "GBR", "GB": "GBR"}

# indicator key -> (label, unit, number format)
INDICATORS = {
    "dec_systems": ("Decentralised systems - final census (Map 3a)", "systems", ",.0f"),
    "dec_pe": ("PE served by decentralised systems - final census (Map 3b)", "PE", ",.0f"),
    "ias_systems": ("Individual systems IAS (Map 2a)", "systems", ",.0f"),
    "ias_pe": ("PE served by IAS (Map 2b)", "PE", ",.0f"),
    "small_plants": ("Small collective plants < 2,000 PE (Map 1a)", "plants", ",.0f"),
    "small_capacity": ("Design capacity of small plants < 2,000 PE (Map 1b)", "PE", ",.0f"),
    "pct_ias_load": ("Share of agglomeration load treated by IAS", "%", ".1f"),
    "pct_small_plants": ("Share of UWWTD plants below 2,000 PE", "%", ".1f"),
    "load_untreated": ("Agglomeration load without treatment", "PE", ",.0f"),
    "pct_reuse": ("Treated wastewater reused", "%", ".1f"),
}


def _table(xl, sheet, header_row):
    df = pd.read_excel(xl, sheet_name=sheet, header=header_row)
    df = df[df["ISO"].astype(str).str.fullmatch(r"[A-Z]{2}")]
    df["iso3"] = df["ISO"].map(ISO2_3)
    return df


def load(path=FILE):
    """-> (census DataFrame one row per country, performance DataFrame, notes dict) or (empty, empty, {}) if missing"""
    if not Path(path).exists():
        return pd.DataFrame(), pd.DataFrame(), {}
    xl = pd.ExcelFile(path)
    m = _table(xl, "Maps_data", 3)
    cols = list(m.columns)
    c = pd.DataFrame({"country": m["Country"], "iso2": m["ISO"], "iso3": m["iso3"],
                      "small_plants": pd.to_numeric(m[cols[2]], errors="coerce"),
                      "small_capacity": pd.to_numeric(m[cols[3]], errors="coerce"),
                      "src_small": m[cols[4]],
                      "ias_systems": pd.to_numeric(m[cols[5]], errors="coerce"),
                      "ias_pe": pd.to_numeric(m[cols[6]], errors="coerce"),
                      "dec_systems": pd.to_numeric(m[cols[7]], errors="coerce"),
                      "dec_pe": pd.to_numeric(m[cols[8]], errors="coerce"),
                      "basis": m[cols[9]]})
    ias = _table(xl, "IAS_agglomerations", 3)
    ic = list(ias.columns)
    ias = pd.DataFrame({"iso3": ias["iso3"], "gen_load": pd.to_numeric(ias[ic[3]], errors="coerce"),
                        "pct_ias_load": pd.to_numeric(ias[ic[5]], errors="coerce") * 100,
                        "load_untreated": pd.to_numeric(ias[ic[7]], errors="coerce")})
    sp = _table(xl, "Small_plants_UWWTD", 3)
    sc = list(sp.columns)
    sp = pd.DataFrame({"iso3": sp["iso3"], "n_lt1000": pd.to_numeric(sp[sc[2]], errors="coerce"),
                       "n_1000_2000": pd.to_numeric(sp[sc[3]], errors="coerce"),
                       "n_2000_10000": pd.to_numeric(sp[sc[5]], errors="coerce"),
                       "n_ge10000": pd.to_numeric(sp[sc[6]], errors="coerce"),
                       "pct_small_plants": pd.to_numeric(sp[sc[7]], errors="coerce") * 100})
    wr = _table(xl, "Water_reuse", 3)
    wc = list(wr.columns)
    wr = pd.DataFrame({"iso3": wr["iso3"], "pct_reuse": pd.to_numeric(wr[wc[2]], errors="coerce") * 100,
                       "sludge_t": pd.to_numeric(wr[wc[3]], errors="coerce")})
    c = c.merge(ias, on="iso3", how="left").merge(sp, on="iso3", how="left").merge(wr, on="iso3", how="left")
    raw = pd.read_excel(xl, sheet_name="Performance_by_size", header=None)
    first = raw[0].astype(str)
    perf = raw[first.isin(["BOD5", "COD", "Total nitrogen (N)", "Total phosphorus (P)"])].iloc[:, :5].copy()
    perf.columns = ["parameter", "lt2000", "2000_10000", "ge10000", "n_small"]
    for k in ["lt2000", "2000_10000", "ge10000"]:
        perf[k] = pd.to_numeric(perf[k], errors="coerce") * 100
    nc = raw[first.str.startswith("%")].iloc[:, :3]
    notes = {"noncompliance": [(str(r[0]), float(r[1]) * 100, float(r[2]) * 100) for r in nc.itertuples(index=False)]}
    return c.reset_index(drop=True), perf, notes


def literature_counts(d, census):
    """literature cases and studies per census country for the selection d"""
    e = d[["case_id", "study_id", "iso"]].explode("iso")
    e = e[e["iso"].isin(set(census["iso3"]))]
    g = e.groupby("iso").agg(cases=("case_id", "nunique"), studies=("study_id", "nunique"))
    out = census[["country", "iso3", "dec_systems", "dec_pe", "ias_systems", "small_plants", "basis"]].copy()
    out = out.merge(g, left_on="iso3", right_index=True, how="left").fillna({"cases": 0, "studies": 0})
    out["cases_per_100k"] = np.where(out["dec_systems"] > 0, out["cases"] / out["dec_systems"] * 1e5, np.nan)
    return out
