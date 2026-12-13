"""Development entry point.

Visual Studio's Folder View can launch this file with the system Python even
when the project has a virtual environment. Hand off to the project venv before
importing Flask so F5 uses the dependencies installed for this project.
"""
import os
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
VENV_PYTHON = BASE_DIR / ".venv" / "Scripts" / "python.exe"

if VENV_PYTHON.exists() and Path(sys.prefix).resolve() != (BASE_DIR / ".venv").resolve():
    result = subprocess.run(
        [str(VENV_PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]],
        cwd=BASE_DIR,
        env=os.environ.copy(),
    )
    raise SystemExit(result.returncode)

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run()
