# Livelihood Pattern Discovery for Skilling Recommendations

Smart India Hackathon 2026, problem statement SIH26097 (Ministry of Social Justice and Empowerment).

This project groups rural blocks by **how their Scheduled Caste workers combine livelihood activities**
(farm wage labour, own-farm cultivation, household industry, non-farm work, and main vs seasonal work).
It then maps each group to skill tracks, each marked "Data-supported" or "Needs expert review". A
single-page dashboard shows the results for non-technical officers.

**Headline:** 1,721 rural blocks (18.5 million SC households, 6 states) fall into 4 groups. These are
mainly farm labour with mostly seasonal work; mainly farm labour with mostly year-round work; a
cultivation + farm labour mix; and a non-farm + farm labour mix. Against the primary-occupation
baseline, the groups separate activities far better (ε² 0.43 vs 0.24, Calinski-Harabasz 756 vs 390)
and are stable (bootstrap ARI 0.88). Silhouette is lower (0.27 vs 0.32); see the report for why.

## Setup (about 5 minutes)
1. Install Python 3.10 or newer.
2. Clone or copy this folder and open a terminal in it.
3. (Optional) Create a virtual environment: `python -m venv .venv`, then activate it
   (`.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on macOS or Linux).
4. Install the packages: `pip install -r requirements.txt`
5. Start the app: `streamlit run app/main.py`
6. Open http://localhost:8501 if it does not open by itself.

All processed outputs are committed, so step 5 works straight after a clone. To rebuild everything
from the raw Census files, run `python src/run_pipeline.py` (about 1 minute). To re-download the raw
files, run `python src/download_data.py`.

## Project structure
```
data/raw/            Census 2011 PCA-SC district tables (.xlsx) + manifest.json
data/processed/      units.csv (activity mix per block), units_with_groups.csv
data/data_notes.md   columns, assumptions, gaps, limitations
src/                 download_data -> prepare_data -> modeling -> skilling (run_pipeline.py runs all)
models/              cluster_model.pkl (fitted K-Means + settings)
app/main.py          Streamlit dashboard
reports/             final_report.md, metrics.json, method_comparison.csv, k_selection.csv,
                     activity_separation.csv, group_vs_rest.csv, group_profiles.csv, skilling_plan.csv
notebooks/           (empty; all steps are scripts so they run end to end)
```

## Decisions
| Decision | Why |
|---|---|
| **Census 2011 PCA-SC instead of a household survey** | No dataset was supplied. Open household-level surveys (RUME/NEEMSIS, NSS, IHDS) need a data-use agreement or registration. The Census is real, public and SC-specific. |
| **Unit = rural SC population of a sub-district** | The finest level at which the Census publishes SC worker categories. It suits block-level planning, but it is not household-level (see Limitations). |
| **6 states** (Bihar, Punjab, Rajasthan, Tamil Nadu, UP, West Bengal) | Large rural SC populations and contrasting livelihood settings, while staying small (6.9 MB). |
| **8-share activity mix** (4 activities × main or seasonal) | Seasonal (< 6 months) work changes what training is feasible, so it is kept separate. Shares are divided by total SC workers and sum to 1. |
| **Square-root (Hellinger) transform** | Standard for compositional data with zeros. It keeps small shares (household industry) from being swamped by large ones. |
| **Single- vs multi-activity units kept together** | Aggregates always mix activities. 594 units have one activity ≥ 70%. A diversity index is reported rather than units being split. |
| **Units with < 100 SC households dropped** | Shares from tiny populations are noisy. In practice only the 22 units with 0 SC households were dropped. |
| **Baseline = largest broad activity** | The literal "primary occupation only" rule from the brief. |
| **k = 4, K-Means** | k = 3 is best on the indices but merges seasonal and year-round farm labour. k = 4 separates them and matches the baseline's 4 groups. K-Means beat GMM and Ward at k = 4 on every index and on stability. Change `FINAL_K` in `src/config.py` to revisit this. |
| **HDBSCAN not chosen** | It left about 51% of blocks unassigned, and every block needs a plan. |
| **Groups smaller than 3% of units not allowed** | Too small to plan programmes for. |
| **Rule-based names and tracks** | Reproducible and auditable. Names use only activity words, never caste or community labels. |
| **"Data-supported" rule** | The activity behind the track is significantly higher in the group (Holm p < 0.01, rank-biserial ≥ 0.3) and ≥ 10% of its work, or the gap is directly measured. Everything else is "Needs expert review". |
| **Place names hidden in the app** | Not personal data, but the brief asks for group-level display only. Codes stay in the CSV for follow-up. |
| **Seed 42 everywhere** | Reproducibility. Seed checks: 30 seeds, ARI 1.00. |

## Using household data later
If student-sourced household data becomes available, build a table with one row per household and the
8 share columns named in `src/config.py` (`ACTIVITIES`), save it as `data/processed/units.csv` with
`unit_id`, `state` and `sc_households` (set to 1), and run `python src/modeling.py` and then
`python src/skilling.py`. Remove names, phone numbers and addresses before saving.

## Limitations (short)
1. Block-level, not household-level.
2. The data is from 2011.
3. No income or job-demand data, so gaps are proxies.
4. "Other work" cannot separate livestock or forest produce.
5. Only 6 states, with Bihar and West Bengal making up half of the units.

Full details are in `reports/final_report.md` and `data/data_notes.md`.
