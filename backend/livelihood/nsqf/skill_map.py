"""Skill knowledge base: livelihood activity -> verified NQR qualifications.

Only qualification ids present in nqr_catalog.json (fetched from www.nqr.gov.in) may appear here;
a test enforces this. Titles, NQR codes, NSQF levels, eligibility and validity are never typed by
hand: they are read from the catalog.

relation:
  "strengthen"  deepens the activity the household already does
  "value_add"   moves up the chain of the same activity (processing, services, enterprise)
  "diversify"   a different activity that fits the household's situation; depends on local demand
"""
import datetime as dt
import json
import re
from functools import lru_cache
from pathlib import Path

CATALOG = Path(__file__).with_name("nqr_catalog.json")

SKILL_MAP = {
    "crop_farming": [(10755, "strengthen"), (13360, "strengthen"), (10754, "strengthen"), (13210, "strengthen"),
                     (10751, "value_add"), (10787, "value_add"), (10792, "diversify")],
    "agri_labour": [(10792, "strengthen"), (13213, "strengthen"), (11992, "value_add"), (10754, "strengthen")],
    "dairy": [(10794, "strengthen"), (13350, "strengthen"), (13349, "value_add"), (12981, "value_add"),
              (13841, "value_add"), (12586, "value_add")],
    "small_livestock": [(10793, "strengthen"), (12994, "strengthen"), (13356, "value_add"), (4009, "strengthen"),
                        (12981, "value_add")],
    "fishing": [(14003, "strengthen")],
    "forest_produce": [(14071, "strengthen"), (13324, "value_add"), (12604, "value_add")],
    "construction_labour": [(9796, "strengthen"), (13819, "strengthen"), (13492, "strengthen"), (9800, "strengthen"),
                            (9775, "strengthen"), (13770, "value_add"), (13772, "value_add"), (12958, "value_add")],
    "nonfarm_casual": [(13770, "diversify"), (9796, "diversify"), (9927, "diversify"), (4122, "diversify")],
    "public_works": [(13819, "strengthen"), (10754, "diversify")],
    "petty_trade": [(12577, "strengthen"), (12569, "strengthen"), (10002, "value_add"), (3586, "value_add"),
                    (12602, "value_add")],
    "handicraft": [(13709, "strengthen"), (13734, "strengthen"), (12701, "strengthen"), (14696, "strengthen"),
                   (14735, "strengthen"), (12604, "strengthen"), (10002, "value_add")],
    "tailoring": [(10200, "strengthen"), (10422, "strengthen"), (10002, "value_add")],
    "transport": [(11354, "strengthen"), (13236, "strengthen"), (9927, "diversify")],
    "repair_services": [(11933, "strengthen"), (2760, "strengthen"), (13772, "strengthen"), (14718, "value_add"),
                        (13359, "value_add")],
    "salaried": [(12569, "diversify"), (10160, "diversify")],
}
# Off-season / diversification options considered for highly seasonal groups (demand unverified).
SEASONAL_DIVERSIFY = [(9796, "diversify"), (13770, "diversify"), (11354, "diversify"), (10793, "diversify")]


@lru_cache
def catalog():
    d = json.loads(CATALOG.read_text(encoding="utf-8"))
    return {q["nqr_id"]: q for q in d["qualifications"]}, d["retrieved_on"]


def entry_requirement(q):
    """Lowest schooling among the eligibility options NQR lists (other options may need experience)."""
    raw = q.get("eligibility_raw") or ""
    if "No Formal Education" in raw:
        return 0, "No formal education required (one listed option)"
    if "Ability to read and write" in raw:
        return 1, "Ability to read and write"
    c = q.get("min_school_class_mentioned")
    if c is None:
        prev = re.search(r"Previous NSQF qualification\|of Level ([\d.]+)", raw)
        return None, (f"Previous NSQF Level {prev.group(1)} qualification (see NQR)" if prev else "See NQR eligibility")
    return c, f"Class {c} (lowest option listed; some options also need experience)"


def is_valid(q, today=None):
    today = today or dt.date.today()
    vt = q.get("valid_till")
    if not vt:
        return None
    d, m, y = (int(x) for x in vt.split("/"))
    return dt.date(y, m, d) >= today
