"""Download Census 2011 Primary Census Abstract for Scheduled Castes (PCA-SC), district files.

Source: Office of the Registrar General & Census Commissioner, India (censusindia.gov.in NADA catalog).
These are public, aggregate tables (no personal data). One .xlsx per district, ~90 KB each.

Usage:  python src/download_data.py            # default six states
        python src/download_data.py 09 10      # chosen census state codes
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
BASE = "https://censusindia.gov.in/nada/index.php"

# Census 2011 state codes. Chosen for large rural SC populations and different livelihood settings.
DEFAULT_STATES = {
    "03": "Punjab",
    "08": "Rajasthan",
    "09": "Uttar Pradesh",
    "10": "Bihar",
    "19": "West Bengal",
    "33": "Tamil Nadu",
}


def _get(url, binary=False, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                return r.read() if binary else r.read().decode("utf-8", "replace")
        except Exception as e:  # network hiccups on the census portal are common
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def list_district_tables():
    q = urllib.parse.quote("PCA (SC) Primary census abstract data for scheduled castes District")
    out = {}
    for page in range(1, 40):
        res = json.loads(_get(f"{BASE}/api/catalog/search?sk={q}&ps=100&page={page}"))["result"]
        if not res["rows"]:
            break
        for r in res["rows"]:
            if r["idno"].startswith("PC11_PCA-SCST-SC-"):
                out[r["idno"]] = r["id"]
    return out


def main(states):
    RAW.mkdir(parents=True, exist_ok=True)
    tables = list_district_tables()
    wanted = {k: v for k, v in tables.items() if k[17:19] in states}
    print(f"{len(wanted)} district files for states {sorted(states)}")
    for idno, cid in sorted(wanted.items()):
        dest = RAW / f"{idno}.xlsx"
        if dest.exists() and dest.stat().st_size > 10_000:
            continue
        page = _get(f"{BASE}/catalog/{cid}/related-materials")
        m = re.search(rf'{BASE}/catalog/{cid}/download/(\d+)', page)
        if not m:
            print("  no download link:", idno)
            continue
        data = _get(m.group(0), binary=True)
        if data[:2] != b"PK":  # xlsx is a zip container
            print("  not an xlsx:", idno)
            continue
        dest.write_bytes(data)
        print("  saved", dest.name, len(data))
    manifest = {"source": "Census of India 2011, PCA for Scheduled Castes (district tables)",
                "portal": BASE, "states": {s: DEFAULT_STATES.get(s, s) for s in states},
                "files": sorted(p.name for p in RAW.glob("*.xlsx"))}
    (RAW / "manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main(set(sys.argv[1:]) or set(DEFAULT_STATES))
