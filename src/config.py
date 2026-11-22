"""Shared settings. Every random step reads SEED from here so results reproduce."""
from pathlib import Path

SEED = 42
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
MODELS = ROOT / "models"
REPORTS = ROOT / "reports"

# Number of groups. Set from the k-selection scan plus interpretability (README "Decisions"):
# k=3 scores best on the indices but merges seasonal and year-round farm labour, which need
# different skilling formats. k=4 separates them at a small cost in silhouette.
# Set FINAL_K = None to let the index rank-average decide alone.
FINAL_K = 4

# Units with fewer SC households than this are dropped: their shares are too noisy to cluster.
MIN_SC_HOUSEHOLDS = 100

STATE_NAMES = {
    "03": "Punjab", "08": "Rajasthan", "09": "Uttar Pradesh",
    "10": "Bihar", "19": "West Bengal", "33": "Tamil Nadu",
}

# The activity mix: 8 shares of SC workers, summing to 1 for each unit.
# "Main" = worked 6+ months in the year; "Seasonal" = Census "marginal" worker (<6 months).
ACTIVITIES = {
    "main_cultivation": "Own-farm cultivation (main)",
    "main_farm_labour": "Farm wage labour (main)",
    "main_household_industry": "Household industry / crafts (main)",
    "main_other_work": "Other work - non-farm wage, services, livestock, salaried (main)",
    "seasonal_cultivation": "Own-farm cultivation (seasonal)",
    "seasonal_farm_labour": "Farm wage labour (seasonal)",
    "seasonal_household_industry": "Household industry / crafts (seasonal)",
    "seasonal_other_work": "Other work (seasonal)",
}
SHORT = {
    "main_cultivation": "Cultivation", "main_farm_labour": "Farm labour",
    "main_household_industry": "Household industry", "main_other_work": "Other work",
    "seasonal_cultivation": "Cultivation (seasonal)", "seasonal_farm_labour": "Farm labour (seasonal)",
    "seasonal_household_industry": "Household industry (seasonal)", "seasonal_other_work": "Other work (seasonal)",
}
ACTIVITY_COLS = list(ACTIVITIES)
# Four broad activities used by the baseline (main + seasonal combined).
BROAD = {
    "Cultivation": ["main_cultivation", "seasonal_cultivation"],
    "Farm labour": ["main_farm_labour", "seasonal_farm_labour"],
    "Household industry": ["main_household_industry", "seasonal_household_industry"],
    "Other work": ["main_other_work", "seasonal_other_work"],
}
