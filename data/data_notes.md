# Data notes

## Source
- **Census of India 2011, Primary Census Abstract for Scheduled Castes (PCA-SC), district tables.**
  Published by the Office of the Registrar General & Census Commissioner on the
  [ORGI NADA catalog](https://censusindia.gov.in/nada/index.php/catalog). The data is public and aggregate.
- 213 district files from 6 states with large rural SC populations: Bihar, Punjab, Rajasthan,
  Tamil Nadu, Uttar Pradesh, West Bengal. Total size 6.9 MB. `python src/download_data.py` re-fetches them.

## Why this data, and what it changes
The brief expects student-sourced, household-level survey data. No such file was supplied. Open
household-level livelihood surveys for India are either restricted (RUME and NEEMSIS need a signed
data-use agreement) or need an account (NSS/PLFS, IHDS). The Census PCA-SC was the best real, openly
downloadable source that is **specific to SC communities**.

**Unit of analysis = the rural SC population of one sub-district (tehsil / CD block), not one household.**
Each unit's "activity mix" is the share of its SC workers in each activity. A group therefore describes
*places* whose SC workforce earns in a similar way. This suits block-level skilling planning
(PM-AJAY works through villages, blocks and districts). It does **not** show how activities combine
inside a single household. The pipeline is written so a household-level file with the same 8 share
columns could be dropped in later (see README, "Using household data").

## Columns used (raw Census name, then project name)
| Raw | Project | Meaning |
|---|---|---|
| State, District, Subdistt | state_code, district_code, subdistrict_code | Census location codes (text) |
| Name | subdistrict_name | Public place name (kept in the CSV, not shown in the app) |
| TRU | filter | Only `Rural` rows at `SUB-DISTRICT` level are kept |
| No_HH_Head | sc_households | Number of SC households |
| TOT_P / TOT_F | sc_population | SC persons |
| TOT_WORK_P | sc_workers | Main + marginal workers |
| MAIN_CL/AL/HH/OT_P | main_* | Main workers (6+ months): cultivator, agricultural labourer, household industry, other |
| MARG_CL/AL/HH/OT_P | seasonal_* | Marginal workers (< 6 months), same four categories |
| MARGWORK_0_3_P | short_seasonal_share | Marginal workers who worked < 3 months |
| P_LIT, F_LIT, P_06 | literacy_rate, female_literacy_rate | Literates / population aged 7+ |

Types: all counts are integers (persons or households). There were **0 missing cells**. Shares are
fractions from 0 to 1.

## Activity-mix representation
- 8 shares = (4 Census activities) × (main vs seasonal). Each is divided by total SC workers, so the
  8 shares sum to 1 for every unit. Seasonal work is kept separate because "works part of the year"
  matters for skilling (short or off-season courses).
- For clustering, shares are square-root transformed (the Hellinger transform). This is a standard
  choice for compositional data that contains zeros. It stops large shares from swamping small but
  meaningful ones such as household industry.
- **Single- vs multi-activity units.** Because units are aggregates, every unit has more than one
  activity. 594 of 1,721 units have one broad activity at 70% or more ("near single-activity"). The
  median unit has 2 activities that each employ at least 10% of workers. Both kinds are kept and
  clustered together. A diversity index (normalised entropy, from 0 to 1) is reported for each group,
  so near-single-activity groups are visible rather than forced into a mix.

## Personal identifiers
None exist: the Census tables are aggregates. Even so:
- The app and the report never show place names or unit ids. They show only group-level numbers.
- `data/processed/units.csv` keeps public geographic codes so officers can trace a group back to
  blocks. It contains no person-level or household-level data.

## Cleaning steps and checks (see `reports/data_quality.json`)
- 9,497 raw rows → 1,743 rural sub-district rows → **1,721 units kept**.
  22 units with no SC households were dropped. A rule drops units with fewer than 100 SC households;
  none met it.
- These consistency checks all passed with 0 failures: male + female = persons; main + marginal =
  workers; workers + non-workers = population; the 4 categories add up to main and marginal workers;
  literate + illiterate = population.
- 0 duplicate rows.

## Assumptions
- A Census "cultivator" works their own or rented land. An "agricultural labourer" works for wages on
  others' land.
- The activity is each worker's **main** economic activity in the reference year. Secondary activities
  of the same person are not recorded.

## Gaps and limitations (please read)
1. **Age.** The data describes 2011. Livelihoods have changed since then (migration, MGNREGA, COVID-19,
   growth in construction and gig work). Treat the groups as a structural baseline and refresh them
   with newer data.
2. **"Other workers" is a broad bucket.** It mixes livestock, fishing, forestry, construction, trade,
   transport, services and salaried jobs. Livestock and forest produce, which the brief names, **cannot
   be separated** in this data.
3. **No income, wage or demand data.** "Gaps" are taken from proxies: seasonal (marginal) work share,
   literacy, and female work participation. Labour-market demand is not observed, so any track that
   depends on demand is marked "needs expert review".
4. **Aggregation.** A unit's mix is an average over its households. Diverse households inside one block
   are hidden (the ecological fallacy). Do not read group results as statements about individual
   households.
5. **Representativeness.** Only 6 states are covered, and Bihar (534 units) and West Bengal (341) carry
   much of the weight. Units are counted equally, whatever their size. The app also reports how many
   SC households each group covers.
6. **Not student-sourced.** The brief's data-quality concerns about student-collected surveys
   (inconsistent coding, small biased samples) do not apply here. The Census has its own known issues:
   women's work, especially unpaid farm and household work, is under-counted, and seasonal work is
   recalled over a full year.
7. **Sub-district boundaries** are as of 2011. Many have changed since.
