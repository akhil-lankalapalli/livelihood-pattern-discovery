"""Central configuration: paths, seeds, activity taxonomy. Every experiment reads from here."""
from pathlib import Path

SEED = 42
PIPELINE_VERSION = "1.0.0"          # bump when preprocessing or features change
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
DEMO_DIR = DATA / "demo"
PLFS_DIR = DATA / "plfs"
ARTIFACTS = ROOT / "artifacts"
CENSUS_REPORTS = ROOT / "reports"    # outputs of the Census 2011 block-level track (src/)
DB_PATH = ROOT / "artifacts" / "intake.sqlite3"

# ---------------------------------------------------------------------------------------------
# Livelihood activity taxonomy (household level). Keys are stable ids used everywhere.
# 'sector' is the conventional primary-occupation category used by the baseline.
# ---------------------------------------------------------------------------------------------
ACTIVITIES = {
    "crop_farming":        {"label": "Crop farming (own/leased land)", "short": "Crop farming",       "sector": "Agriculture"},
    "agri_labour":         {"label": "Agricultural wage labour",       "short": "Farm labour",        "sector": "Labour"},
    "dairy":               {"label": "Dairy (cattle/buffalo, milk sale)", "short": "Dairy",           "sector": "Livestock"},
    "small_livestock":     {"label": "Goat, sheep, poultry or pig rearing", "short": "Small livestock", "sector": "Livestock"},
    "fishing":             {"label": "Fishing / fish farming",         "short": "Fishing",            "sector": "Livestock"},
    "forest_produce":      {"label": "Forest produce collection",      "short": "Forest produce",     "sector": "Agriculture"},
    "construction_labour": {"label": "Construction labour",            "short": "Construction",       "sector": "Labour"},
    "nonfarm_casual":      {"label": "Other non-farm casual labour (brick kiln, loading)", "short": "Non-farm casual", "sector": "Labour"},
    "public_works":        {"label": "Public works (MGNREGA)",         "short": "MGNREGA work",       "sector": "Labour"},
    "petty_trade":         {"label": "Small shop / vending / trade",   "short": "Small trade",        "sector": "Business"},
    "handicraft":          {"label": "Handicraft / weaving / leather / bamboo work", "short": "Handicraft", "sector": "Manufacturing"},
    "tailoring":           {"label": "Tailoring / home-based manufacturing", "short": "Tailoring",    "sector": "Manufacturing"},
    "transport":           {"label": "Driving / transport",            "short": "Driving",            "sector": "Services"},
    "repair_services":     {"label": "Repair / electrical / mobile services", "short": "Repair services", "sector": "Services"},
    "salaried":            {"label": "Regular salaried job",           "short": "Salaried job",       "sector": "Services"},
}
ACTIVITY_IDS = list(ACTIVITIES)
SECTORS = ["Agriculture", "Livestock", "Labour", "Business", "Manufacturing", "Services"]

EDUCATION_LEVELS = ["none", "primary", "middle", "secondary", "higher_secondary", "graduate"]
# Highest school class each level implies (used for NSQF eligibility checks).
EDUCATION_TO_CLASS = {"none": 0, "primary": 5, "middle": 8, "secondary": 10,
                      "higher_secondary": 12, "graduate": 15}

# Column names that must never enter the pipeline (personal identifiers).
PII_PATTERNS = ["name", "phone", "mobile", "aadhaar", "aadhar", "address", "email", "voter",
                "ration_card", "bank", "account", "ifsc", "photo", "gps", "latitude", "longitude",
                "caste", "jati", "religion"]
