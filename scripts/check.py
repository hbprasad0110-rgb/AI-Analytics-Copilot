"""Run the repository's offline checks, stopping on the first failure."""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(command, cwd=ROOT):
    print(f"\n> {' '.join(command)}", flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend-only", action="store_true")
    args = parser.parse_args()
    run([sys.executable, "-m", "ruff", "check", "--select", "E9,F63,F7,F82", "backend", "db", "scripts"])
    run([sys.executable, "-m", "pytest", "backend/tests", "-q", "-p", "no:cacheprovider"])
    run([sys.executable, "backend/evals/run.py"])
    if not args.backend_only:
        npm = shutil.which("npm.cmd" if sys.platform == "win32" else "npm")
        if not npm:
            raise SystemExit("npm was not found; install Node.js and run npm ci in frontend/.")
        run([npm, "test"], ROOT / "frontend")
        run([npm, "run", "build"], ROOT / "frontend")
    print("\nOffline verification passed.")


if __name__ == "__main__":
    main()
