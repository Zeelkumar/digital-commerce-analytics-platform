"""Create a hashed lock from the eight direct dependencies in the active project environment."""
import importlib.metadata
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import venv

root = Path(__file__).resolve().parents[1]
os.chdir(root)
if sys.version_info[:2] != (3, 11) or sys.prefix == sys.base_prefix:
    sys.exit("Run with .venv/bin/python (Python 3.11).")
names = [x.strip() for x in Path("requirements.txt").read_text().splitlines()
         if x.strip() and not x.lstrip().startswith("#")]
if not names or not all(re.fullmatch(r"[a-zA-Z0-9_.-]+", n) for n in names):
    sys.exit("Expected plain package names in requirements.txt.")
pins = [f"{n}=={importlib.metadata.version(n)}" for n in names]
print("Keeping installed direct dependencies:", *pins, sep="\n", flush=True)


def run(*args):
    subprocess.run(args, check=True)


with tempfile.TemporaryDirectory() as folder:
    tmp = Path(folder)
    tool = tmp / "tools"
    test = tmp / "check"
    venv.create(tool, with_pip=True)
    run(tool / "bin/python", "-m", "pip", "install", "uv")
    inputs = tmp / "direct.in"
    inputs.write_text("\n".join(pins) + "\n")
    lock = tmp / "requirements.txt"
    run(tool / "bin/uv", "pip", "compile", inputs, "--python-version", "3.11",
        "--universal", "--generate-hashes", "--no-header", "--no-annotate",
        "--quiet", "-o", lock)
    venv.create(test, with_pip=True)
    py = test / "bin/python"
    run(py, "-m", "pip", "install", "--require-hashes", "-r", lock)
    run(py, "-m", "pip", "check")
    run(py, "-m", "pytest", "-q")
    Path("requirements.lock").write_bytes(lock.read_bytes())
    print("Saved requirements.lock after tests passed.")
