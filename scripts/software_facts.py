"""
software_facts.py

Writes docs/software_facts.md, the facts for the software-availability section: program size, repository size,
tested Python versions, required packages with minimum versions, run times and contact. The test-suite counts and
run time come from ``--tests`` (runs pytest) and are kept in docs/software_facts.json for later runs without it.

Usage: python scripts/software_facts.py [--tests]
"""

from __future__ import annotations

import json
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OUT = ROOT / "docs" / "software_facts.md"
STATE = ROOT / "docs" / "software_facts.json"
CONTACT = "Martin Zach, AIT Austrian Institute of Technology, martin.zach@ait.ac.at"
CITIES = ("tallinn", "naples", "south_westphalia", "granollers")
REPEAT = 3


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def python_files() -> dict[str, list[Path]]:
    files = [ROOT / f for f in git("ls-files", "*.py").split()]
    return {
        "model modules (repository root)": [f for f in files if f.parent == ROOT],
        "scripts": [f for f in files if f.parent.name == "scripts"],
        "tests": [f for f in files if "tests" in f.relative_to(ROOT).parts],
    }


def count_lines(paths: list[Path]) -> tuple[int, int]:
    """Physical lines and code lines (without blank lines, comments and docstring-only lines)."""
    total = code = 0
    for p in paths:
        in_doc = False
        for line in p.read_text(encoding="utf-8").splitlines():
            total += 1
            s = line.strip()
            if in_doc:
                in_doc = not (s.endswith('"""') or s.endswith("'''"))
                continue
            if s.startswith(('"""', "'''")):
                q = s[:3]
                in_doc = not (len(s) >= 6 and s.endswith(q))
                continue
            if s and not s.startswith("#"):
                code += 1
    return total, code


def repo_size() -> dict[str, float]:
    tracked = sum((ROOT / f).stat().st_size for f in git("ls-files", "-z").split("\0") if f and (ROOT / f).is_file())
    objs = dict(line.split(": ") for line in git("count-objects", "-v").splitlines())
    return {
        "tracked files (MB)": tracked / 1e6,
        "files": len([f for f in git("ls-files").split("\n") if f]),
        "git objects, packed (MB)": (int(objs["size-pack"]) + int(objs["size"])) / 1024,
    }


def requirements() -> list[tuple[str, str, str]]:
    rows = []
    for name, use in (("requirements.txt", "runtime"), ("requirements-dev.txt", "tests, port verification")):
        for line in (ROOT / name).read_text(encoding="utf-8").splitlines():
            m = re.match(r"^([A-Za-z0-9_.-]+)\s*>=\s*([0-9.]+)", line.strip())
            if m:
                rows.append((m.group(1), m.group(2), use))
    return rows


def ci_pythons() -> list[str]:
    text = "".join(p.read_text(encoding="utf-8") for p in (ROOT / ".github" / "workflows").glob("*.yml"))
    m = re.search(r"python-version:\s*\[([^\]]+)\]", text)
    return [v.strip().strip("\"'") for v in m.group(1).split(",")] if m else []


def run_times() -> dict[str, float]:
    from run_model import get_city, run
    from update_golden import PKM_METHOD

    out = {}
    run(get_city("tallinn"), 1.0, PKM_METHOD)  # imports and table caches
    for c in CITIES:
        city = get_city(c)
        t = []
        for _ in range(REPEAT):
            t0 = time.perf_counter()
            run(city, 1.0, PKM_METHOD)
            t.append(time.perf_counter() - t0)
        out[c] = min(t)
    return out


def run_tests() -> dict:
    t0 = time.perf_counter()
    p = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=ROOT, capture_output=True, text=True
    )
    seconds = time.perf_counter() - t0
    last = [line for line in p.stdout.splitlines() if " in " in line and ("passed" in line or "failed" in line)][-1]
    counts = {k: int(n) for n, k in re.findall(r"(\d+) (passed|failed|skipped|xfailed|xpassed|errors?)", last)}
    import importlib.util

    return {
        "counts": counts,
        "seconds": seconds,
        "python": platform.python_version(),
        "pysd": importlib.util.find_spec("pysd") is not None,
        "commit": git("rev-parse", "--short", "HEAD").strip(),
    }


def report(state: dict) -> str:
    import numpy as np
    import pandas as pd

    files = python_files()
    loc = {k: count_lines(v) for k, v in files.items()}
    size = repo_size()
    req = requirements()
    rt = state["run_times"]
    tests = state.get("tests")
    lines_tab = "\n".join(f"| {k} | {len(files[k])} | {t:,} | {c:,} |" for k, (t, c) in loc.items())
    no_tests = [v for k, v in loc.items() if k != "tests"]
    req_tab = "\n".join(f"| {n} | {v} | {u} |" for n, v, u in req)
    rt_tab = "\n".join(f"| {c} | {s:.2f} |" for c, s in rt.items())
    test_line = (
        (
            f"{', '.join(f'{n} {k}' for k, n in tests['counts'].items())}; {tests['seconds'] / 60:.1f} min "
            f"(Python {tests['python']}, PySD {'installed' if tests['pysd'] else 'not installed'}, commit "
            f"`{tests['commit']}`)"
        )
        if tests
        else "not run (`--tests`)"
    )
    return f"""# Software facts

Generated by `scripts/software_facts.py` (`--tests` also runs the test suite). Run times on the machine that ran
the script: Python {state["python"]}, {state["machine"]}, numpy {np.__version__}, pandas {pd.__version__}.

## Size

| part | files | lines | code lines |
|---|---:|---:|---:|
{lines_tab}

Python without tests: {sum(t for t, _ in no_tests):,} lines, {sum(c for _, c in no_tests):,} code lines (without
blank lines, comments and docstrings). Repository: {size["files"]} tracked files, {size["tracked files (MB)"]:.1f} MB;
git objects {size["git objects, packed (MB)"]:.1f} MB.

## Python and packages

Python {", ".join(ci_pythons())} (CI, `.github/workflows`); `requires-python` >= 3.11 in `pyproject.toml`. The lower
bounds below are the versions of the Python 3.11 test environment.

| package | minimum version | needed for |
|---|---|---|
{req_tab}

Optional, for the scripts that build input data from domain-model rasters (`scripts/build_*_microclimate.py`,
`scripts/build_naples_flooding.py`): xarray, rasterio, geopandas, shapely.

## Run times

One model run (all sub-models, 2019-2050, PI = 1, pkm method `centroid`), fastest of {REPEAT} runs after one warm-up run
(imports and input files read), seconds:

| city | seconds |
|---|---:|
{rt_tab}

Test suite: {test_line}.

## Contact

{CONTACT}.
"""


def main(argv: list[str]) -> int:
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    if "--tests" in argv:
        state["tests"] = run_tests()
    state.update(
        run_times=run_times(), python=platform.python_version(), machine=f"{platform.machine()}, {platform.system()}"
    )
    STATE.write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8")
    OUT.write_text(report(state), encoding="utf-8")
    print("->", OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
