"""Start the whole platform with one command:   python run.py

- builds the React frontend once (needs Node.js 18+) if frontend/dist is missing,
- runs the ML pipeline once if artifacts/latest is missing,
- serves API + dashboard at http://127.0.0.1:8000
Options: --rebuild-frontend, --retrain, --port 8000
"""
import argparse
import shutil
import socket
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sh(cmd, cwd):
    print("$", " ".join(cmd), f"(in {cwd.name})", flush=True)
    subprocess.run(cmd, cwd=cwd, check=True, shell=sys.platform == "win32")


def port_busy(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


def platform_answers(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=3) as r:
            body = r.read()
            return b'"status":"ok"' in body and b'"pipeline_version"' in body   # this platform's API
    except Exception:
        return False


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
    if port_busy(a.port):
        if platform_answers(a.port):
            print(f"\nThe platform is already running. Open http://127.0.0.1:{a.port}\n")
            return
        sys.exit(f"\nPort {a.port} is used by another program. Close it, or run:  python run.py --port {a.port + 1}\n")
    print(f"\nOpen http://127.0.0.1:{a.port}   (press Ctrl+C to stop)\n", flush=True)
    sh([sys.executable, "-m", "uvicorn", "api.main:app", "--port", str(a.port)], ROOT / "backend")


if __name__ == "__main__":
    main()
