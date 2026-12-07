"""AI assistant for the SOLUCIR apps: answers questions from the app data with Google Gemini.

How it works
- The app data are turned into short text documents (one per case / IPL / summary table).
- For each question, the most relevant documents are found with BM25 keyword search.
- Only those documents (plus a short overview) are sent to Gemini, with the instruction to
  answer only from them and to cite the case / IPL identifiers.

Setup: set the environment variable GEMINI_API_KEY (free key from https://aistudio.google.com/apikey).
Optional: GEMINI_MODEL (default gemini-3.5-flash-lite, with fall-backs if a model is not available).
The key is never written in the code or shown in the page.
"""
import json
import math
import os
import re
import threading
import time
import urllib.error
import urllib.request
from collections import Counter, deque

from dash import Input, Output, State, dcc, html, no_update

MODELS = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-3.5-flash-lite", "gemini-3.6-flash",
                      "gemini-3.1-flash-lite", "gemini-2.5-flash"] if m]
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MAX_Q = 1000            # characters per question
MAX_CTX = 30000         # characters of retrieved documents per question
TOP_K = 14
RATE = (10, 60)         # at most 10 questions per 60 s for the whole server (free-tier friendly)
_calls = deque()
_lock = threading.Lock()

STOP = set("""a an and are as at be by for from has have how in is it its of on or that the this to was were what which
who why with does do did can could would should many much more most than there their they them these those about into
per not no yes all any each other some such only also between within over under il la le di da e che""".split())


def tokens(text):
    return [w for w in re.findall(r"[a-zà-ÿ0-9][a-zà-ÿ0-9\-\.]*", str(text).lower()) if w not in STOP and len(w) > 1]


SYN = {"greek": "greece", "spanish": "spain", "german": "germany", "dutch": "netherlands", "french": "france",
       "italian": "italy", "portuguese": "portugal", "swedish": "sweden", "danish": "denmark", "finnish": "finland",
       "austrian": "austria", "belgian": "belgium", "polish": "poland", "irish": "ireland", "british": "kingdom",
       "nbs": "nature-based", "wetland": "wetlands", "membranes": "membrane", "costs": "cost", "barrier": "barriers"}


class Index:
    """Small BM25 index over (doc_id, title, text) documents."""

    def __init__(self, docs, overview=""):
        self.docs = [d for d in docs if d[2]]
        self.overview = overview
        self.tf = [Counter(tokens(t + " " + x)) for _, t, x in self.docs]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = (sum(self.len) / len(self.len)) if self.len else 1
        df = Counter(w for c in self.tf for w in c)
        n = len(self.docs)
        self.idf = {w: math.log(1 + (n - k + 0.5) / (k + 0.5)) for w, k in df.items()}

    def search(self, query, k=TOP_K):
        q = tokens(query)
        q += [SYN[w] for w in q if w in SYN]
        ids = {w.upper() for w in re.findall(r"\b(?:ipl\s?\d+|s\d{2,3})\b", query, re.I)}
        scores = []
        for i, c in enumerate(self.tf):
            sc = 0.0
            for w in q:
                f = c.get(w, 0)
                if f:
                    sc += self.idf.get(w, 0) * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * self.len[i] / self.avg))
            did = self.docs[i][0].upper().replace(" ", "")
            if any(did.startswith(x.replace(" ", "")) for x in ids):
                sc += 50
            if self.docs[i][0].startswith("SUMMARY"):
                sc *= 1.3
            scores.append(sc)
        order = sorted(range(len(scores)), key=lambda i: -scores[i])
        out, size = [], 0
        for i in order[:k * 3]:
            if scores[i] <= 0 and out:
                break
            d = self.docs[i]
            block = f"[{d[0]}] {d[1]}\n{d[2]}"
            if size + len(block) > MAX_CTX:
                continue
            out.append(block)
            size += len(block)
            if len(out) >= k:
                break
        return out


SYSTEM = """You are the data assistant of the SOLUCIR project app "{app}".
Answer ONLY with information found in the DATA below (an overview and the most relevant records of the app database).
Rules:
- If the data do not contain the answer, say so clearly and suggest which tab of the app could help. Never invent numbers, studies or plants.
- Cite the identifiers in square brackets that you used, e.g. [S012-C1] or [IPL5].
- When you give counts or percentages, say what they refer to (cases, studies or IPLs) and that they come from the app data.
- Missing values ("Not known", "Not applicable", "No answer", "not reported") are not zero.
- Be concise: short paragraphs or a short list. Answer in the language of the question.
"""


def _allowed():
    now = time.time()
    with _lock:
        while _calls and now - _calls[0] > RATE[1]:
            _calls.popleft()
        if len(_calls) >= RATE[0]:
            return False
        _calls.append(now)
        return True


def ask(index, question, history, app_name):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return ("The AI assistant is not configured: the server has no GEMINI_API_KEY. "
                "Add the key as a secret in the hosting settings (see README).")
    if not _allowed():
        return "Too many questions in the last minute. Please wait a few seconds and try again."
    ctx = index.search(question + " " + " ".join(h["q"] for h in history[-2:]))
    data = "OVERVIEW\n" + index.overview + "\n\nRELEVANT RECORDS\n" + "\n\n".join(ctx)
    contents = []
    for h in history[-4:]:
        contents += [{"role": "user", "parts": [{"text": h["q"]}]}, {"role": "model", "parts": [{"text": h["a"]}]}]
    contents.append({"role": "user", "parts": [{"text": f"DATA:\n{data}\n\nQUESTION: {question}"}]})
    body = {"system_instruction": {"parts": [{"text": SYSTEM.format(app=app_name)}]},
            "contents": contents, "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1200}}
    last = ""
    for model in MODELS:
        req = urllib.request.Request(API.format(model=model), data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                res = json.loads(r.read())
            parts = res.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts).strip()
            return text or "The model returned an empty answer. Please rephrase the question."
        except urllib.error.HTTPError as e:
            last = f"{e.code}"
            if e.code in (404, 400) and "not found" in e.read().decode(errors="ignore").lower():
                continue          # model name not available: try the next one
            if e.code == 429:
                return "The free Gemini quota is used up for now. Please try again in a minute (or tomorrow)."
            if e.code in (400, 403):
                return "The AI service refused the request (check that the GEMINI_API_KEY is valid)."
            continue
        except Exception as e:  # network or timeout
            last = type(e).__name__
            continue
    return f"The AI service is not reachable at the moment ({last}). Please try again later."


# ---------------------------------------------------------------------------- layout + callbacks
EXAMPLES = {
    "lit": ["Which European case studies treat greywater for toilet flushing?",
            "What are the most common limitations reported for constructed wetlands?",
            "How many cases report CAPEX, and what values are reported?",
            "Which countries have the most decentralised plants in the census?"],
    "ipl": ["Which IPLs use nature-based solutions and what is their removal performance?",
            "What non-technical barriers did the Greek IPLs report?",
            "Compare the challenges of the IPLs with the literature.",
            "Which IPLs report CAPEX and OPEX?"],
}


def layout(kind):
    return html.Div([
        html.Div([
            html.H3("Ask the data (AI assistant)"),
            html.P("Questions are answered by Google Gemini using only the records of this app's database. "
                   "Answers cite the cases or IPLs used. Check important numbers in the other tabs: the assistant can make mistakes.",
                   className="note"),
        ], className="card-head"),
        html.Div([html.Button(q, id={"type": "ai-ex", "i": i}, className="btn ghost ai-ex", n_clicks=0)
                  for i, q in enumerate(EXAMPLES[kind])], className="ai-examples"),
        dcc.Loading(html.Div(id="ai-log", className="ai-log"), type="dot", color="#13B5A7"),
        html.Div([dcc.Input(id="ai-q", type="text", placeholder="Type a question and press Enter…", debounce=False,
                            maxLength=MAX_Q, className="ai-input", n_submit=0),
                  html.Button("Ask", id="ai-send", className="btn", n_clicks=0),
                  html.Button("Clear", id="ai-clear", className="btn ghost", n_clicks=0)], className="ai-row"),
        html.P("Do not enter personal or confidential information. Questions are sent to Google's Gemini API.",
               className="note ai-foot"),
    ], className="card ai-card")


def _render(history):
    out = []
    for h in history:
        out.append(html.Div(h["q"], className="ai-msg ai-user"))
        out.append(html.Div(dcc.Markdown(h["a"]), className="ai-msg ai-bot"))
    return out


def register(app, get_index, app_name, kind):
    """Add the store and callbacks. get_index() returns an Index (built lazily on the first question)."""
    from dash import ALL, ctx

    @app.callback(Output("ai-q", "value"), Input({"type": "ai-ex", "i": ALL}, "n_clicks"), prevent_initial_call=True)
    def example(_):
        t = ctx.triggered_id
        if not t or not ctx.triggered[0]["value"]:
            return no_update
        return EXAMPLES[kind][t["i"]]

    @app.callback(Output("ai-log", "children"), Output("ai-store", "data"), Output("ai-q", "value", allow_duplicate=True),
                  Input("ai-send", "n_clicks"), Input("ai-q", "n_submit"), Input("ai-clear", "n_clicks"),
                  State("ai-q", "value"), State("ai-store", "data"), prevent_initial_call="initial_duplicate")
    def chat(_b, _s, _c, q, hist):
        hist = hist or []
        trig = ctx.triggered_id
        if trig == "ai-clear":
            return [], [], ""
        if trig not in ("ai-send", "ai-q") or not (q or "").strip():
            return _render(hist), hist, no_update
        q = q.strip()[:MAX_Q]
        a = ask(get_index(), q, hist, app_name)
        hist = (hist + [{"q": q, "a": a}])[-10:]
        return _render(hist), hist, ""
