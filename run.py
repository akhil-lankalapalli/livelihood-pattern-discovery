"""Start the whole platform with one command:   python run.py

- builds the React frontend once (needs Node.js 18+) if frontend/dist is missing,
- runs the ML pipeline once if artifacts/latest is missing,
- serves API + dashboard at http://127.0.0.1:8000
Options: --rebuild-frontend, --retrain, --port 8000
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sh(cmd, cwd):
    print("$", " ".join(cmd), f"(in {cwd.name})", flush=True)
    subprocess.run(cmd, cwd=cwd, check=True, shell=sys.platform == "win32")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild-frontend", action="store_true")
    ap.add_argument("--retrain", action="store_true")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args()
    fe = ROOT / "frontend"
    if a.rebuild_frontend or not (fe / "dist" / "index.html").exists():
        if not shutil.which("npm"):
            sys.exit("Node.js/npm is needed once to build the dashboard: https://nodejs.org")
        if not (fe / "node_modules").exists():
            sh(["npm", "install", "--no-audit", "--no-fund"], fe)
        sh(["npm", "run", "build"], fe)
    if a.retrain or not (ROOT / "artifacts" / "latest" / "results.json").exists():
        sh([sys.executable, "-m", "livelihood.pipeline"], ROOT / "backend")
    print(f"\nOpen http://127.0.0.1:{a.port}\n", flush=True)
    sh([sys.executable, "-m", "uvicorn", "api.main:app", "--port", str(a.port)], ROOT / "backend")


if __name__ == "__main__":
    main()
