"""Fetch verified qualification details from the National Qualifications Register (NQR, NCVET).

Every qualification in the skill knowledge base comes from this script, not from memory.
For each NQR qualification id we store: title, NQR code, NSQF level, sector, hours, eligibility,
awarding body, approval and validity dates, job description, the source URL and the retrieval date.

Run:  python -m livelihood.nsqf.fetch_nqr        (from backend/; about 1 minute)
Output: livelihood/nsqf/nqr_catalog.json
"""
import datetime as dt
import html
import json
import re
import time
import urllib.request
from pathlib import Path

OUT = Path(__file__).with_name("nqr_catalog.json")
BASE = "https://www.nqr.gov.in/qualifications/"

# NQR qualification ids chosen for rural livelihood activities (entry level, NSQF 2-4 mostly).
# The ids were found by browsing NQR sector listings; the activity mapping lives in skill_map.py.
QUAL_IDS = [
    # Agriculture, livestock, dairy, fisheries, forestry
    10794, 13349, 13350, 12981, 4009, 10793, 12994, 13356, 10755, 13360, 10754, 13210, 10792, 13213,
    11992, 10751, 10623, 13359, 10787, 14071, 13324, 14003, 13841,
    # Construction and plumbing
    9796, 13819, 13492, 13770, 13772, 9775, 9800, 12958,
    # Food processing
    3586, 12602, 10870, 14437, 12586,
    # Apparel, handicrafts, handloom, leather
    10200, 10422, 12604, 13709, 13734, 12701, 14696, 14735,
    # Electronics, solar, repair
    2760, 11933, 14718,
    # Transport and logistics
    11354, 13236, 9927, 4122,
    # Retail and micro-enterprise
    12569, 12577, 10002,
    # Care and services
    10160, 3969, 12491,
]

FIELDS = {
    "nqr_code": r"NQR Code:\|([^|]+)",
    "sector": r"\|Sector\|([^|]+)",
    "nsqf_level": r"\|Level\|Level ([\d.]+)",
    "max_hours": r"Maximum : ([\d.]+)",
    "min_hours": r"Minimum : ([\d.]+)",
    "approved_on": r"Originally Approved: \|([\d/]+)",
    "valid_till": r"Valid Till: ([\d/]+)",
    "awarding_body": r"Awarding Bodies\|([^|]+)",
    "awarding_body_type": r"Type of Organisation\|([^|]+)",
    "proposed_occupation": r"Proposed Occupation\|([^|]+)",
    "qualification_type": r"Qualifcation Type\|([^|]+)",
    "applicability": r"Qualifcation By Applicability\|([^|]+)",
    "job_description": r"Job Description\|([^|]+)",
}


def _text(page):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S)
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"<[^>]+>", "|", t)
    t = re.sub(r"(\|\s*)+", "|", t)
    return html.unescape(t)


def parse(qid, page):
    t = _text(page)
    title = re.search(r"<title>([^<]+)</title>", page)
    rec = {"nqr_id": qid, "source_url": BASE + str(qid)}
    m = re.search(r"\|([^|]+)\|\1\|NQR Code:", t)  # the title is printed twice before the code
    rec["title"] = (m.group(1) if m else (title.group(1) if title else "")).strip()
    for k, pat in FIELDS.items():
        mm = re.search(pat, t)
        rec[k] = mm.group(1).strip() if mm else None
    # Eligibility block: keep the raw text, and pull out the lowest school class mentioned.
    el = re.search(r"Eligibility Criteria\|(.*?)\|Progression Pathway", t)
    rec["eligibility_raw"] = el.group(1) if el else None
    classes = [int(x) for x in re.findall(r"\|(\d{1,2})(?:th|st|nd|rd)\s*\|", "|" + (rec["eligibility_raw"] or "") + "|")]
    rec["min_school_class_mentioned"] = min(classes) if classes else None
    raw = rec["nqr_code"] or ""
    m2 = re.search(r"QG-[\w.\-]+?-V[\d.]+-[A-Z]+|\d{4}/[A-Z]+/[A-Z]+/\d+", raw)
    rec["nqr_code_raw"], rec["nqr_code"] = raw, (m2.group(0) if m2 else raw.strip())
    for k in ("nsqf_level", "max_hours", "min_hours"):
        if rec[k] is not None:
            rec[k] = float(rec[k])
    return rec


def fetch(ids=QUAL_IDS):
    today = dt.date.today().isoformat()
    out = []
    for qid in ids:
        req = urllib.request.Request(BASE + str(qid), headers={"User-Agent": "Mozilla/5.0"})
        for attempt in range(3):
            try:
                page = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(3)
        rec = parse(qid, page)
        rec["retrieved_on"] = today
        out.append(rec)
        print(f"{qid}: {rec['title']} | {rec['nqr_code']} | L{rec['nsqf_level']} | valid till {rec['valid_till']}")
    OUT.write_text(json.dumps({"source": "National Qualifications Register (NCVET), https://www.nqr.gov.in",
                               "retrieved_on": today, "qualifications": out}, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


if __name__ == "__main__":
    fetch()
