---
title: SOLUCIR IPL Explorer
emoji: 💧
colorFrom: green
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
short_description: SOLUCIR interactive data explorer with AI assistant
---

# SOLUCIR – Pilot plants (IPLs) explorer

Interactive dashboard of the 19 SOLUCIR IPLs (harmonised questionnaires, `data/SOLUCIR_IPL_analysis.xlsx`).
Same structure and palette as the literature app.

## Run (Windows)
* Double-click **START_APP.bat**, then open http://127.0.0.1:8051
* or in Anaconda Prompt, inside this folder: `python app_solucir.py`
* First time only: `pip install -r requirements.txt`

## Tabs
Overview · IPL profile · Questionnaire modules (M1–M7) · Technologies & maturity · Performance & costs ·
Social, governance & risks · Open answers (themes) · Evidence map · Map · Comparison with literature · Data & method

The *Comparison with literature* tab uses the literature database (`data/SOLUCIR_Thesis_Database_v46_TRL.xlsx`) and the
official census (`data/Decentralised_WWT_Europe_results.xlsx`), included in this folder.
Files: `app_solucir.py` (app), `ipl_prep.py` (data), `figures_ipl.py` (charts); shared modules from the literature app.


## Online version and AI assistant

* **Hosting:** the folder is ready for a Docker host (Hugging Face Spaces, Render). The `Dockerfile` starts
  `gunicorn app_solucir:server` on the port given by the host (`PORT`, default 7860).
* **AI assistant (tab "Ask the data (AI)"):** questions are answered by Google Gemini using only the app data
  (`chat_ai.py`, `knowledge.py`). Each question retrieves the most relevant records (BM25 keyword search) and sends
  only those to Gemini, which must cite the identifiers it used.
* **Secret:** set `GEMINI_API_KEY` in the host settings (Hugging Face: *Settings → Variables and secrets → New secret*;
  Render: *Environment*). Never put the key in the files. Optional `GEMINI_MODEL` (default `gemini-3.5-flash-lite`).
* Without the key the app works normally and the AI tab shows a short message.
* Limits: at most 10 questions per minute for the whole server, plus the free Gemini quota.
