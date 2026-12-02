"""Measure the complete course submission, arena and quality runner with ub-mode."""

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
from collections import Counter
from contextlib import chdir
from itertools import batched
from pathlib import Path
from tempfile import TemporaryDirectory

from mutator.edn import loads

SOURCE = Path("gomoku.py")
SOURCES = (SOURCE, Path("dev/arena.py"), Path("tools/quality.py"))
SNAPSHOT = (*SOURCES, Path("tools/check_skeleton.py"), Path("archive/players/uct.py"))
METRICS = Path(".metrics")


def editable_lines() -> set[int]:
    markers = []
    for number, line in enumerate(SOURCE.read_text().splitlines(), 1):
        if line.strip() == "#" * 75:
            markers.append(number)
    if len(markers) != 6:
        raise ValueError("Expected three pairs of course edit markers")
    return {
        line for start, end in batched(markers, 2) for line in range(start + 1, end)
    }


def run_metrics(workers: int) -> None:
    os.environ.update(
        SDL_VIDEODRIVER="dummy",
        SDL_AUDIODRIVER="dummy",
        PYGAME_HIDE_SUPPORT_PROMPT="1",
        OPENBLAS_NUM_THREADS="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    tests = ["-m", "unittest", "discover", "-s", "tests", "-q"]
    lcov = Path("target/coverage/python/lcov.info")
    lcov.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["coverage", "run", "--branch", "--source=.", *tests], check=True)
    selected = ",".join(map(str, SOURCES))
    subprocess.run(["coverage", "lcov", "--include", selected, "-o", lcov], check=True)

    subprocess.run(["crapper", "--use-existing-coverage", *SOURCES], check=True)
    subprocess.run(["dryer", "--threshold", "0.8", *SOURCES], check=True)
    with (METRICS / "mutation.log").open("w") as log:
        result = subprocess.run(
            [
                "mutator",
                "--use-existing-coverage",
                "--mutate-all",
                "--max-workers",
                str(workers),
                "--test-command",
                shlex.join([sys.executable, *tests]),
                *SOURCES,
            ],
            stdout=log,
        )
    if result.returncode != 3:
        result.check_returncode()


def namespace_sites(source: Path) -> dict[str, int]:
    sites = {}
    for path in (METRICS / "mutate").glob("*.edn"):
        data = loads(path.read_text())
        if data["source"] == str(source):
            sites[data["namespace"]] = sum(form["sites"] for form in data["forms"])
    return sites


def mutation_counts(report: str, source: Path, sites: int) -> tuple[Counter, Counter]:
    rows = re.findall(
        rf"^(KILLED|SURVIVED|UNCOVERED)\s+{re.escape(str(source))}:(\d+)", report, re.M
    )
    if not rows or len(rows) != sites:
        raise ValueError(
            f"Expected {sites} mutation results for {source}, found {len(rows)}"
        )
    allowed = editable_lines() if source == SOURCE else set()
    return Counter(status for status, _ in rows), Counter(
        status for status, line in rows if int(line) in allowed
    )


def check_reports() -> int:
    report = (METRICS / "mutation.log").read_text()
    print(report, end="")
    entries = loads((METRICS / "crap.edn").read_text())["entries"]
    duplicates = loads((METRICS / "dry.edn").read_text())["candidates"]
    failures = bool(duplicates)
    for path in SOURCES:
        namespaces = namespace_sites(path)
        worst = max(
            entry["crap"] for entry in entries if entry["namespace"] in namespaces
        )
        totals, editable = mutation_counts(report, path, sum(namespaces.values()))
        print(f"{path}: CRAP max={worst:g}, mutations={dict(totals)}")
        if path == SOURCE:
            print(f"Editable regions: {dict(editable)}")
        if worst >= 10 or totals["SURVIVED"] or totals["UNCOVERED"]:
            failures = True
    return int(failures)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4, help="parallel mutant tests")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    # Mutator restores the initial source at exit. Give it an isolated copy so
    # it cannot revert edits made in the working tree during a run.
    with TemporaryDirectory(prefix="gomoku-quality-") as directory, chdir(directory):
        for path in SNAPSHOT:
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / path, path)
        shutil.copytree(
            root / "tests", "tests", ignore=shutil.ignore_patterns("__pycache__")
        )
        run_metrics(args.workers)
        result = check_reports()
        shutil.copytree(METRICS, root / METRICS, dirs_exist_ok=True)
        shutil.copytree("target/coverage", root / "target/coverage", dirs_exist_ok=True)
    return result


if __name__ == "__main__":
    sys.exit(main())
