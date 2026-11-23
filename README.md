# Livelihood Pattern Discovery & NSQF Skilling Recommendation Platform

Smart India Hackathon 2026 · **SIH26097** · Ministry of Social Justice and Empowerment · PM-AJAY (GIA component)

The platform groups households by their **complete combination of livelihood activities** using
unsupervised machine learning, instead of their primary occupation alone. Each data-driven group is
then translated into **verified NSQF qualifications** from the National Qualifications Register.
It includes a scientific evaluation suite, a planning dashboard, PDF and CSV reports, and an optional
English/Hindi voice assistant for household mapping.

```
HOUSEHOLD DATA → VALIDATION → MULTI-ACTIVITY REPRESENTATION → UNSUPERVISED CLUSTERING
→ SCIENTIFIC VALIDATION (vs primary-occupation baseline) → PROFILING → NSQF MAPPING → PLANNING DASHBOARD
```

> **Data honesty.** No open household-level livelihood dataset for SC communities could be obtained
> without registration. The household-level platform therefore runs on a clearly labelled
> **SYNTHETIC demonstration dataset**. Every screen, export and PDF says so. A PLFS adapter is ready
> for real data. A separate **real-data track** applies the same idea to public Census 2011 SC tables
> at block level (see [Data](#data)).

## Run it (one command)

Requirements: Python 3.10+, and Node.js 18+ (needed once, to build the dashboard).

```bash
pip install -r requirements.txt
```

```bash
python run.py
```

Then open http://127.0.0.1:8000. If port 8000 is used by another program, run `python run.py --port 8001`
and open http://127.0.0.1:8001 instead. The first run builds the frontend. Trained artifacts are committed,
so no retraining is needed. Use `python run.py --retrain` to re-run the full experiment (about 4–5 minutes).

Development mode (hot reload): `uvicorn api.main:app --reload` in `backend/`, plus `npm run dev` in
`frontend/` (port 5173, with `/api` proxied to 8000).

Tests: `cd backend` and then `python -m pytest -q` (44 tests).

## Headline results (synthetic demonstration data, seed 42)

| Metric (same Hellinger effort-share space) | Primary-occupation baseline (6 groups) | **K-Means, k = 6** |
|---|---|---|
| Silhouette | 0.167 | **0.280** |
| Davies-Bouldin (lower is better) | 2.194 | **1.624** |
| Calinski-Harabasz | 258 | **409** |
| Explained activity-mix variance R² | 0.351 | **0.461** |
| Within-group Jaccard similarity of activity sets | 0.323 | **0.416** |
| Activity coverage (share of a household's activities typical of its group) | 0.594 | **0.668** |
| Activity separation, Cramér's V / Kruskal ε² | 0.480 / 0.290 | **0.579 / 0.392** |
| Bootstrap ARI (30 refits): mean / 5th percentile | 1.0 (fixed rule) | 0.920 / 0.672 |
| Seed ARI (20 seeds): mean / min | 1.0 (fixed rule) | 0.961 / 0.741 |
| Sub-sample ARI at 50% / 70% / 90% | – | 0.93 / 0.94 / 0.96 |

Discovered groups: **Farm labour + Construction + MGNREGA work** (629) · **Dairy + Crop farming** (478) ·
**Small livestock + Crop farming + Forest produce** (419) · **Mixed: Small trade, Driving, Repair services** (394) ·
**Handicraft + Tailoring** (250) · **Fishing** (230). 52 households are flagged *atypical* instead of being
forced into a group.

Because the generator planted these structures, these scores show that the **method works**. They are
not findings about real households.

## What is inside

| Area | Where | Notes |
|---|---|---|
| Synthetic household generator | `backend/livelihood/data/synthetic.py` | Seeded and documented. Injects duplicates, missing values and invalid values to exercise validation. Its hidden labels are used only in one recovery test. |
| PLFS adapter | `backend/livelihood/data/plfs_adapter.py` | Maps principal/subsidiary status and NIC-2008 codes to the 15 activities. Tested on a fixture only. |
| Validation | `livelihood/preprocessing.py` | Drops PII columns, refuses mixed data sources, de-duplicates, sets impossible values to missing, reports missing values, flags outliers (IQR). |
| Features | `livelihood/features.py` | Effort shares (income where reported, else months) → Hellinger. Alternative representations: binary/Jaccard, Gower mixed data, raw shares, months-only, 5% threshold. |
| Baseline | `livelihood/baseline.py` | Primary occupation → Agriculture / Livestock / Labour / Business / Manufacturing / Services. |
| Algorithms | `livelihood/clustering.py` | K-Means, GMM, Ward, average-link Jaccard, average-link Gower, K-Modes, K-Prototypes, DBSCAN (knee eps), HDBSCAN. |
| Validation suite | `livelihood/evaluation.py` | Native and common-space silhouette, DB, CH, noise %, group sizes, within/between Jaccard, coverage, Cramér's V, ε², NMI, bootstrap / seed / sub-sample stability, per-cluster Jaccard (Hennig). |
| Experiment | `livelihood/pipeline.py` | Selection rule, robustness to preprocessing and representation, feature importance, UMAP/PCA, versioned artifacts with data SHA-256. |
| Profiling | `livelihood/profiling.py` | Dominant / secondary / distinguishing activities (Fisher exact, Holm), combinations, income share, months, education, skills, confidence, data-supported gaps. |
| NSQF knowledge base | `livelihood/nsqf/` | `fetch_nqr.py` fetched **57 qualifications from nqr.gov.in** (code, level, eligibility, hours, awarding body, validity, URL). `skill_map.py` links activities to these records only (a test enforces this). |
| Recommender | `livelihood/recommender.py` | Evidence status, confidence, eligibility share, validity flag, estimated (not confirmed) demand; providers marked "not verified". |
| Voice assistant | `livelihood/voice/` + `frontend/src/pages/Voice.tsx` | Browser Web Speech API for STT and TTS (en-IN, hi-IN). Rule-based extraction shows evidence words and never guesses. Asks consent, confirms, then saves. |
| API | `backend/api/main.py` | FastAPI with Pydantic validation. ML logic stays out of the routes. SQLite intake (PostgreSQL via `LIVELIHOOD_DB_URL`). |
| Reports | `livelihood/reporting.py` | PDF (ReportLab) covering all 10 required sections, plus 3 CSV exports. |
| Dashboard | `frontend/` | React, TypeScript, Vite, Tailwind, ECharts, Framer Motion. 9 screens. |
| Census track (real data) | `src/`, `reports/`, `app/` | Earlier block-level analysis of Census 2011 PCA-SC (1,721 rural sub-districts). Summarised on the Data Sources screen. |

## Decisions

| Decision | Why |
|---|---|
| **Synthetic demo + PLFS adapter** for household level | Real household data needs registration or a data-use agreement. Synthetic data is labelled everywhere and never mixed with real data (the pipeline raises an error). |
| **Effort share** (income share, else share of months) as the main representation | It captures *how much* each activity matters, not just whether it is present. The basis is recorded per household. |
| **Hellinger transform** | Standard for compositions with zeros. Euclidean distance becomes the Hellinger distance. |
| **k chosen by stability, then silhouette** (k = 3–8) | On this data silhouette, DB and CH improve with every extra split (exact combinations form tight clumps), so they cannot choose k alone. Rule: bootstrap ARI ≥ 0.85 and every group's cluster-wise Jaccard ≥ 0.75 (Hennig 2007), then the best native silhouette. The cap of 8 is for planning usability. |
| **Final model** chosen by a rank-average of silhouette, DB, CH, Cramér's V and bootstrap ARI, among admissible candidates (noise ≤ 10%, ARI ≥ 0.75, smallest group ≥ 2%) | Mechanical and documented in `results.json`. HDBSCAN scores higher on silhouette but leaves 27% of households unassigned. |
| **Atypical flag** (Tukey rule on distance to own centroid) | Every household gets a plan, but outliers are shown and not hidden. |
| **Names generated from data** | Dominant activities (≥ 60%) plus strong secondary ones (≥ 30%). These describe the group; they are not social categories. |
| **NQR records fetched, not typed** | No invented codes or levels. Expired validity is flagged (6 of 57 on 2026-11-23). |
| **Rule-based voice NLU** | Deterministic: it can only return what was said, with the matching words shown as evidence. |
| **No caste field, no inference** | Eligibility comes from programme records. PLFS social group is used only as recorded, and only for filtering. |

## Data

| Dataset | Status | Granularity | Used for |
|---|---|---|---|
| `data/demo/households_SYNTHETIC_DEMO.csv` (2,430 rows → 2,400 households) | **Synthetic** | Household | Platform, models, tests |
| Census 2011 PCA for Scheduled Castes (213 district files, 6 states) | Real, public | Sub-district aggregate | Real-data track |
| National Qualifications Register (57 records, retrieved 2026-11-23) | Real, public | Qualification | Skill knowledge base |
| PLFS unit-level (MoSPI) | Not included (needs registration) | Person / household | Adapter ready |

**To use PLFS:** download the unit-level files from microdata.gov.in, export person records to CSV with
the columns listed in `plfs_adapter.REQUIRED`, call `to_households(...)`, save the result as a CSV, and
run `run(raw_path=...)` from `livelihood.pipeline`.

## Limitations
1. The household results are synthetic. They prove the pipeline, not facts about SC households.
2. No labour-market demand or training-centre data is used, so "diversify" tracks need local validation, and demand figures are estimates.
3. The voice assistant covers English and Hindi. Other languages depend on the browser and are not yet translated. Chrome's speech recognition may send audio to Google.
4. NQR validity changes over time. Re-run `python -m livelihood.nsqf.fetch_nqr` before use.
5. Access control is minimal: household exports need a key, and there are no user accounts. Production use needs proper authentication.
6. PCA and UMAP plots are exploratory and are not evidence of cluster quality.
