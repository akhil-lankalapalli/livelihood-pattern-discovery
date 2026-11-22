# Livelihood Pattern Discovery for Skilling Recommendations
**SIH 2026 · PS SIH26097 · Ministry of Social Justice and Empowerment · PM-AJAY (Grant-in-Aid component)**

> Every recommendation here is a planning aid. It is **not** final policy. Tracks marked "Needs expert
> review" must be checked against local job demand and training supply before use.

## 1. Problem
Skilling programmes are organised by qualification category, such as agriculture or construction. Rural
SC workers usually combine several activities: wage work on others' farms, cultivation of their own
plots, household crafts, and non-farm work. Much of this work lasts only part of the year. A
single-category view misses that mix, so courses do not match how people actually earn. This project
groups places by their **SC activity mix** and turns each group into a skilling plan.

## 2. Data
| | |
|---|---|
| Source | Census of India 2011, Primary Census Abstract for Scheduled Castes (district tables, ORGI) |
| Coverage | 6 states: Bihar, Punjab, Rajasthan, Tamil Nadu, Uttar Pradesh, West Bengal. 213 district files |
| Unit | Rural SC population of one sub-district (tehsil / CD block). **1,721 units, 18.5 million SC households** |
| Quality | 0 missing values, 0 duplicates, all 7 internal consistency checks passed. 22 units with no SC households dropped |
| Identifiers | None (aggregate data). The app and this report show group-level results only |

**Important deviation from the brief.** No student-sourced household file was supplied. Open
household-level livelihood surveys for India are restricted (they need a data-use agreement or
registration). The Census PCA-SC is real, public and SC-specific, but it is aggregated to sub-district
level. A group therefore describes *blocks whose SC workers earn in similar ways*, not individual
households. See `data/data_notes.md` for the full notes.

**Activity mix.** Each unit gets 8 shares of its SC workers: {cultivation, farm wage labour, household
industry, other work} × {main (6+ months), seasonal (< 6 months)}. The 8 shares sum to 1. Shares are
square-root (Hellinger) transformed before clustering.

## 3. Method
1. **Baseline (mandatory):** assign each unit to its single largest activity (primary occupation). This
   gives 4 groups: farm labour 1,303 units, other work 260, cultivation 151, household industry 7.
2. **Candidates:** K-Means, Gaussian Mixture (full covariance), Ward hierarchical clustering, each for
   k = 3…9, plus HDBSCAN. Any configuration with a group smaller than 3% of units was ruled out.
3. **Choosing k:** first the rank-average of silhouette, Davies-Bouldin and Calinski-Harabasz, then an
   interpretability check. k = 3 ranked best but merged seasonal and year-round farm labour, which need
   different course formats. **k = 4 was chosen.** It also matches the baseline's number of groups.
4. **Evaluation:** the three indices; activity separation (Kruskal-Wallis with ε² per activity, and
   one-sided Mann-Whitney tests for each group against the rest, with rank-biserial effect sizes and
   Holm correction); stability (50 bootstrap refits, ARI against the full-data solution and between
   runs, plus 30 random seeds).
5. All randomness uses seed 42. `python src/run_pipeline.py` reproduces every number.

## 4. Results: metrics vs baseline
| Metric | Baseline (primary occupation, 4 groups) | **Chosen: K-Means, k = 4** | Better |
|---|---|---|---|
| Silhouette (higher is better) | **0.315** | 0.273 | Baseline |
| Davies-Bouldin (lower is better) | **0.971** | 1.197 | Baseline |
| Calinski-Harabasz (higher is better) | 390 | **756** | Model |
| Activity separation, mean ε² (higher is better) | 0.239 | **0.435** | Model |
| Bootstrap ARI vs full data (50 runs) | 1.00 (fixed rule) | 0.883 (5th percentile 0.769) | n/a |
| Bootstrap pairwise ARI | 1.00 (fixed rule) | 0.839 | n/a |
| Seed ARI (30 seeds) | 1.00 (fixed rule) | 1.000 (min 1.000) | n/a |
| Smallest group | 0.4% (7 units) | **20%** | Model |

**Honest reading.** The model beats the baseline on between-group spread (Calinski-Harabasz),
on how clearly activities separate the groups (ε² is higher for **all 8 activities**), and on group
balance. It does **not** beat the baseline on silhouette or Davies-Bouldin. Those two indices favour
the baseline partly because it puts 76% of units into one "farm labour" group and makes a 7-unit group.
That structure is easy to score well on, but it is useless for planning. The model is stable: resampling
changes few assignments, and random seeds change none.

All methods tried (full table: `reports/method_comparison.csv`; k scan: `reports/k_selection.csv`):

| Method | k | Silhouette | DB | CH | ε² | Bootstrap ARI |
|---|---|---|---|---|---|---|
| **K-Means (chosen)** | 4 | 0.273 | 1.197 | 756 | 0.435 | 0.883 |
| Gaussian Mixture | 4 | 0.256 | 1.249 | 682 | 0.426 | 0.803 |
| Ward hierarchical | 4 | 0.235 | 1.257 | 625 | 0.421 | 0.477 |
| K-Means (best on indices) | 3 | 0.321 | 1.171 | 781 | 0.334 | 0.933 |
| HDBSCAN | 2 | 0.490* | 0.575* | 139* | 0.048 | – |

\*HDBSCAN scores cover only the 49% of units it assigned. It left 51% as noise, so it is unusable when
every block needs a plan.

Activity separation per activity (Kruskal-Wallis ε², model vs baseline): seasonal farm labour 0.68 vs
0.35; main farm labour 0.61 vs 0.39; seasonal cultivation 0.52 vs 0.21; main cultivation 0.49 vs 0.23;
main other work 0.48 vs 0.37; seasonal other work 0.35 vs 0.23; seasonal household industry 0.20 vs
0.06; main household industry 0.15 vs 0.09. All p < 0.001.

## 5. The groups
"Significantly higher" means a one-sided Mann-Whitney test against all other units, Holm-corrected
p < 0.01, and rank-biserial effect ≥ 0.3.

| # | Name | Units | SC households | Activity mix | Significantly higher (effect) | Where |
|---|---|---|---|---|---|---|
| 1 | Mainly farm labour, mostly seasonal work | 596 (35%) | 5.5 M | Farm labour 69%, non-farm 17%, cultivation 10%; 52% seasonal | Seasonal farm labour (0.95), seasonal household industry (0.43) | Bihar 61%, UP 20%, WB 16% |
| 2 | Mainly farm labour, mostly year-round work | 419 (24%) | 4.3 M | Farm labour 72%, non-farm 17%; 29% seasonal | Main farm labour (0.97) | Bihar 39%, TN 35%, WB 15% |
| 3 | Cultivation + farm labour mix | 362 (21%) | 5.1 M | Cultivation 39%, farm labour 37%, non-farm 21% | Main cultivation (0.98), seasonal cultivation (0.85) | Rajasthan 52%, UP 33% |
| 4 | Non-farm work + farm labour mix, mostly year-round work | 344 (20%) | 3.7 M | Non-farm 51%, farm labour 32%, cultivation 11% | Main other work (0.96), seasonal other work (0.67), main household industry (0.52) | WB 42%, Punjab 15%, TN 15% |

Gaps (from the data):
- **Group 1:** 52% of workers are seasonal (median across all units: 37%). 69% depend on farm wage
  labour. Literacy is 54% (median 59%).
- **Group 2:** 72% depend on farm wage labour.
- **Group 3:** 39% cultivate their own land, but farm size, irrigation and crop income are not observed.
- **Group 4:** only 19% of SC women do paid work (median 27%).

## 6. Skilling plan
| Group | Recommended skill track | Why | Status |
|---|---|---|---|
| 1 | Short off-season courses (4–8 weeks) timed to the lean season, with Recognition of Prior Learning | 52% seasonal; courses must not cost a working season | Data-supported |
| 1 | Construction trades (assistant mason, bar-bender, electrician / plumber helper) | Common non-farm route for seasonal farm workers; demand unverified | Needs expert review |
| 1 | Farm machinery operation and maintenance | 69% already work on farms | Data-supported |
| 1 | Craft and home-based production through SHGs | Household industry is higher than elsewhere but only 4% | Needs expert review |
| 1 | Foundational literacy, numeracy and digital literacy bundled with courses | Literacy is below the median | Data-supported |
| 2 | Farm machinery operation and maintenance | 72% farm labour, year-round | Data-supported |
| 2 | Dairy, goat and poultry rearing as a second income | Little time to retrain; livestock is not observed in the data | Needs expert review |
| 3 | Improved cultivation (organic grower, micro-irrigation technician, nursery work) | Cultivation is 39%, far above other groups | Data-supported |
| 3 | Farmer producer groups, post-harvest handling and market linkage | Land and crop data are missing | Needs expert review |
| 4 | Non-farm service trades (electrician, mobile repair, driving and logistics, retail) | 51% already do non-farm work; local demand is unknown | Needs expert review |
| 4 | Entrepreneurship and micro-enterprise support (PM-AJAY GIA income-generating assets) | Higher literacy (69%) and a non-farm base; credit and market data are missing | Needs expert review |
| 4 | Craft and home-based production through SHGs | Household industry is higher than elsewhere but only 6% | Needs expert review |
| 4 | Women-focused courses close to home | Female work participation is 19% vs 27%; the cause is unknown | Needs expert review |

**Status rule.** A track is "Data-supported" when the activity behind it is significantly higher in the
group *and* employs ≥ 10% of its workers, or when the gap behind it is measured directly (seasonal
share, literacy). Otherwise it is "Needs expert review". The rules are in `src/skilling.py`.

## 7. Limitations
1. **Block-level, not household-level data.** Results describe places. They cannot say how a single
   household combines activities, and reading them that way is the ecological fallacy.
2. **The data is from 2011.** Livelihoods have since changed through migration, MGNREGA, COVID-19, and
   growth in construction and gig work. Refresh with PLFS or NSS data, or the next Census, before
   relying on this.
3. **No income, wage or demand data.** "Gaps" are proxies. Whether a track is in demand locally is
   unknown, which is why most non-farm tracks need review.
4. **"Other work" is a catch-all.** Livestock, forest produce, fishing, construction, trade, services
   and salaried work cannot be separated.
5. **Representativeness.** There are 6 states, and Bihar plus West Bengal make up 51% of units. Units
   are weighted equally regardless of size. The Census is known to under-count women's work. The results
   do not generalise to states that were not included, such as those in the North-East or the hill states.
6. **Silhouette and Davies-Bouldin favour the baseline.** The groups are useful and stable, but they
   overlap. Blocks near group borders (the middle of the map) should be judged case by case.

## 8. Reproduce
```bash
pip install -r requirements.txt
python src/run_pipeline.py      # rebuilds data/processed, models, reports (raw data is in the repo)
streamlit run app/main.py
```
