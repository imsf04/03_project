"""Precheck and run the intra-group candidate PK."""

from __future__ import annotations

import argparse
import ast
import json
import re
import runpy
import sys
from collections.abc import Callable
from datetime import datetime
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from time import perf_counter
from typing import cast

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for extra in (ROOT, ROOT / "dev", ROOT / "tools"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import arena  # noqa: E402
from check_skeleton import check_skeleton  # noqa: E402  # pyright: ignore[reportMissingImports]

ALLOWED_IMPORTS = {"pygame", "numpy", "time"}
DEFAULT_NAMES = ("yPeng", "zhZhang", "kWang")
SEED_A = 7101
SEED_B = 7102

State = tuple[np.ndarray, np.ndarray, np.ndarray]
Judge = Callable[[State], tuple[bool, np.ndarray]]
Player = Callable[[State, int], tuple[int, int]]


def default_paths() -> list[Path]:
    """Return the candidate files that currently exist."""
    return [
        path
        for name in DEFAULT_NAMES
        if (path := ROOT / "candidates" / f"{name}.py").exists()
    ]


def resolve_path(path: Path) -> Path:
    """Resolve a CLI path against the repository root."""
    return path if path.is_absolute() else ROOT / path


def relative(path: Path) -> str:
    """Return a repository-relative path when possible."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def top_level_imports(path: Path) -> set[str]:
    """Collect the modules imported at the top level of *path*."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    return names


def make_state(
    black: tuple[tuple[int, int], ...] = (),
    white: tuple[tuple[int, int], ...] = (),
) -> State:
    """Build a connected board with the given stones."""
    rows, cols = arena.game.NUM_OF_ROWS, arena.game.NUM_OF_COLS
    board = np.zeros((rows, cols), dtype=int)
    for r, c in black:
        board[r, c] = 1
    for r, c in white:
        board[r, c] = -1
    edge_h = np.ones((rows, cols - 1), dtype=bool)
    edge_v = np.ones((rows - 1, cols), dtype=bool)
    return board, edge_h, edge_v


def judge_state(
    judge: Judge | None,
    state: State,
) -> bool | None:
    """Return a judge call's game-over flag, or None if it raised."""
    if not callable(judge):
        return None
    try:
        finished, _ = judge(state)
    except Exception:
        return None
    return bool(finished)


def precheck(path: Path) -> dict:
    """Return the two-tier eligibility report for one candidate."""
    data = path.read_bytes()
    report: dict = {
        "name": path.stem,
        "path": relative(path),
        "sha256": sha256(data).hexdigest(),
        "bytes": len(data),
        "lines": data.count(b"\n"),
    }
    try:
        source = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        report["error"] = f"not UTF-8: {exc}"
        return report
    report["crlf"] = not re.search(r"(?<!\r)\n|\r(?!\n)", source)
    normalized = source.replace("\r\n", "\n").replace("\n", "\r\n").encode()
    try:
        check_skeleton(normalized)
        report["protected"] = True
    except SystemExit as exc:
        report["protected"] = False
        report["protected_error"] = str(exc)
    try:
        imports = top_level_imports(path)
        report["imports"] = sorted(imports)
        report["imports_ok"] = imports <= ALLOWED_IMPORTS
    except SyntaxError as exc:
        report["imports"] = []
        report["imports_ok"] = False
        report["syntax_error"] = str(exc)
    try:
        namespace = runpy.run_path(str(path))
        report["load"] = True
    except Exception as exc:
        report["load"] = False
        report["load_error"] = f"{type(exc).__name__}: {exc}"
        return report
    best_move = cast("Player | None", namespace.get("best_move"))
    judge = cast("Judge | None", namespace.get("check_result"))
    report["main"] = callable(namespace.get("main"))
    report["best_move"] = callable(best_move)
    report["check_result"] = callable(judge)
    report["check_win"] = judge_state(
        judge, make_state(black=((8, 2), (8, 3), (8, 4), (8, 5), (8, 6)))
    )
    report["check_four"] = judge_state(
        judge, make_state(black=((8, 2), (8, 3), (8, 4), (8, 5)))
    )
    report["check_six"] = judge_state(
        judge,
        make_state(black=((8, 2), (8, 3), (8, 4), (8, 5), (8, 6), (8, 7))),
    )
    if callable(best_move):
        np.random.seed(SEED_A)
        state = arena.initial_state()
        start = perf_counter()
        try:
            point = best_move(state, 1)
            elapsed = perf_counter() - start
            r, c = int(point[0]), int(point[1])
            board = state[0]
            report["best_move_seconds"] = round(elapsed, 3)
            report["best_move_legal"] = (
                0 <= r < board.shape[0] and 0 <= c < board.shape[1] and board[r, c] == 0
            )
        except Exception as exc:
            report["best_move_seconds"] = None
            report["best_move_legal"] = False
            report["best_move_error"] = f"{type(exc).__name__}: {exc}"
    else:
        report["best_move_seconds"] = None
        report["best_move_legal"] = False
    report["runnable"] = bool(report.get("load") and report.get("best_move_legal"))
    report["adoptable"] = bool(
        report.get("crlf")
        and report.get("protected")
        and report.get("imports_ok")
        and report.get("load")
        and report.get("best_move_legal")
        and report.get("main")
        and report.get("check_win") is True
        and report.get("check_four") is False
    )
    return report


def flag(value: object) -> str:
    """Render a boolean report field for the console table."""
    return "Y" if value else "n"


def print_reports(reports: list[dict]) -> None:
    """Print the precheck table and any blocking details."""
    header = (
        f"{'name':<9} {'sha':<8} {'crlf':<4} {'prot':<4} {'imp':<3} "
        f"{'load':<4} {'move':<4} {'sec':>6} {'win':<3} {'no4':<3} "
        f"{'six':<3} {'main':<4} {'run':<3} {'adopt':<5}"
    )
    print(header)
    print("-" * len(header))
    for report in reports:
        seconds = report.get("best_move_seconds")
        seconds_text = "-" if seconds is None else f"{seconds:.2f}"
        print(
            f"{report['name']:<9} {report['sha256'][:8]:<8} "
            f"{flag(report.get('crlf')):<4} {flag(report.get('protected')):<4} "
            f"{flag(report.get('imports_ok')):<3} {flag(report.get('load')):<4} "
            f"{flag(report.get('best_move_legal')):<4} {seconds_text:>6} "
            f"{flag(report.get('check_win')):<3} "
            f"{flag(report.get('check_four') is False):<3} "
            f"{flag(report.get('check_six')):<3} {flag(report.get('main')):<4} "
            f"{flag(report.get('runnable')):<3} {flag(report.get('adoptable')):<5}"
        )
        for key in ("error", "protected_error", "load_error", "best_move_error"):
            if report.get(key):
                print(f"  {key}: {report[key]}")


def side_seconds(match: dict, color: int) -> float:
    """Sum the thinking time of one side in a recorded game."""
    return sum(
        float(move["seconds"]) for move in match["moves"] if move["color"] == color
    )


def run_game(black: Path, white: Path, seed: int, out_dir: Path) -> dict:
    """Record and replay one game, returning a compact result."""
    label = f"{black.stem}-black-vs-{white.stem}-white-s{seed}"
    path = out_dir / f"{label}.json"
    try:
        match = arena.record(black, white, seed)
        arena.replay(match)
        path.write_text(json.dumps(match, separators=(",", ":")) + "\n")
        board_winner = match["result"]["board_winner"]
        winner = black.stem if board_winner == 1 else white.stem
        return {
            "file": relative(path),
            "seed": seed,
            "black": black.stem,
            "white": white.stem,
            "winner": winner,
            "draw": board_winner == 0,
            "seconds": {
                black.stem: round(side_seconds(match, 1), 3),
                white.stem: round(side_seconds(match, -1), 3),
            },
        }
    except Exception as exc:
        error = {
            "error": f"{type(exc).__name__}: {exc}",
            "seed": seed,
            "black": black.stem,
            "white": white.stem,
        }
        path.write_text(json.dumps(error, indent=2) + "\n")
        return {"file": relative(path), **error}


def run_pair(a: Path, b: Path, out_dir: Path, seed_a: int, seed_b: int) -> dict:
    """Play two rounds with swapped colours and different seeds."""
    games = [
        run_game(a, b, seed_a, out_dir),
        run_game(b, a, seed_b, out_dir),
    ]
    a_wins = sum(game.get("winner") == a.stem for game in games)
    b_wins = sum(game.get("winner") == b.stem for game in games)
    a_seconds = sum(game.get("seconds", {}).get(a.stem, 0.0) for game in games)
    b_seconds = sum(game.get("seconds", {}).get(b.stem, 0.0) for game in games)
    draws = sum(bool(game.get("draw")) for game in games)
    if any("error" in game for game in games):
        winner = None
    elif a_wins == 2:
        winner = a.stem
    elif b_wins == 2:
        winner = b.stem
    elif a_seconds < b_seconds:
        winner = a.stem
    elif b_seconds < a_seconds:
        winner = b.stem
    else:
        winner = None
    return {
        "a": a.stem,
        "b": b.stem,
        "seed_a": seed_a,
        "seed_b": seed_b,
        "a_wins": a_wins,
        "b_wins": b_wins,
        "draws": draws,
        "a_seconds": round(a_seconds, 3),
        "b_seconds": round(b_seconds, 3),
        "winner": winner,
        "games": games,
    }


def run_pk(
    paths: list[Path],
    out_dir: Path,
    seed_a: int,
    seed_b: int,
    rounds: int = 3,
    seed_pairs: list[tuple[int, int]] | None = None,
) -> dict:
    """Validate the candidates and run every pair."""
    reports = [precheck(path) for path in paths]
    print_reports(reports)
    broken = [report["name"] for report in reports if not report["runnable"]]
    if broken:
        raise SystemExit(f"Not runnable: {', '.join(broken)}")
    for report in reports:
        if not report["adoptable"]:
            print(f"warning: {report['name']} may compete but is not adoptable as-is")
    out_dir.mkdir(parents=True, exist_ok=True)
    games_dir = out_dir / "games"
    games_dir.mkdir(exist_ok=True)
    matches = []
    pairs = seed_pairs or [(seed_a + 2 * r, seed_b + 2 * r) for r in range(rounds)]
    for round_a, round_b in pairs:
        for a, b in combinations(paths, 2):
            matches.append(run_pair(a, b, games_dir, round_a, round_b))
    stats = {
        path.stem: {
            "points": 0.0,
            "match_wins": 0,
            "match_draws": 0,
            "game_wins": 0,
            "game_draws": 0,
            "seconds": 0.0,
        }
        for path in paths
    }
    for match in matches:
        for name in (match["a"], match["b"]):
            if name == match["a"]:
                stats[name]["seconds"] += match["a_seconds"]
            else:
                stats[name]["seconds"] += match["b_seconds"]
        if match["winner"] is None:
            for name in (match["a"], match["b"]):
                stats[name]["points"] += 0.5
                stats[name]["match_draws"] += 1
        else:
            stats[match["winner"]]["points"] += 1
            stats[match["winner"]]["match_wins"] += 1
        for game in match["games"]:
            if game.get("winner"):
                stats[game["winner"]]["game_wins"] += 1
            if game.get("draw"):
                stats[game["winner"]]["game_draws"] += 1
    ranking_names = sorted(
        stats,
        key=lambda name: (-stats[name]["points"], stats[name]["seconds"], name),
    )
    summary = {
        "generated": datetime.now().isoformat(timespec="seconds"),
        "seeds": [seed for pair in pairs for seed in pair],
        "rounds": len(pairs),
        "candidates": [
            {
                "name": report["name"],
                "path": report["path"],
                "sha256": report["sha256"],
                "protected": report.get("protected"),
                "imports_ok": report.get("imports_ok"),
                "runnable": report["runnable"],
                "adoptable": report["adoptable"],
            }
            for report in reports
        ],
        "matches": matches,
        "ranking": [
            {"rank": rank, "name": name, **stats[name]}
            for rank, name in enumerate(ranking_names, start=1)
        ],
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    write_markdown(summary, out_dir / "summary.md")
    return summary


def write_markdown(summary: dict, path: Path) -> None:
    """Write a compact human-readable summary."""
    lines = [
        "# Candidate PK",
        "",
        f"Generated: {summary['generated']}",
        f"Seeds: {', '.join(map(str, summary['seeds']))}",
        f"Rounds: {summary['rounds']} x 2 games per pair",
        "",
        "Draws are scored as white wins; game wins include draws.",
        "",
        "| rank | candidate | points | match wins | game wins | draws | seconds | adoptable |",
        "| ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    adoptable = {item["name"]: item["adoptable"] for item in summary["candidates"]}
    for row in summary["ranking"]:
        lines.append(
            f"| {row['rank']} | {row['name']} | {row['points']:g} | "
            f"{row['match_wins']} | {row['game_wins']} | {row['game_draws']} | "
            f"{row['seconds']:.1f} | "
            f"{'yes' if adoptable[row['name']] else 'no'} |"
        )
    lines.extend(["", "## Matches", ""])
    for match in summary["matches"]:
        lines.append(
            f"- [{match['seed_a']}/{match['seed_b']}] {match['a']} vs {match['b']}: "
            f"{match['a_wins']}-{match['b_wins']} games ({match['draws']} draws), "
            f"winner {match['winner'] or 'draw'}, "
            f"{match['a_seconds']:.1f}s vs {match['b_seconds']:.1f}s"
        )
    path.write_text("\n".join(lines) + "\n")


def main() -> None:
    """Parse arguments and dispatch precheck or run."""
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    pre = sub.add_parser("precheck", help="validate candidate files")
    pre.add_argument("paths", nargs="*", type=Path)
    pre.add_argument("--json", action="store_true", help="print JSON")
    run = sub.add_parser("run", help="run the round robin")
    run.add_argument("paths", nargs="*", type=Path)
    run.add_argument("--out", type=Path, default=None)
    run.add_argument("--seed-a", type=int, default=SEED_A)
    run.add_argument("--seed-b", type=int, default=SEED_B)
    run.add_argument("--rounds", type=int, default=3, help="seed pairs per pairing")
    run.add_argument(
        "--seeds",
        nargs="+",
        type=int,
        default=None,
        help="explicit even seed list, e.g. --seeds 42 5002 2026 31 51 79",
    )
    args = parser.parse_args()
    paths = [resolve_path(path) for path in (args.paths or default_paths())]
    if not paths:
        raise SystemExit("No candidates found under candidates/.")
    if args.command == "precheck":
        reports = [precheck(path) for path in paths]
        if args.json:
            print(json.dumps(reports, indent=2))
        else:
            print_reports(reports)
        return
    out_dir = args.out or ROOT / "candidates" / "results" / datetime.now().strftime(
        "%Y-%m-%d"
    )
    seed_pairs = None
    if args.seeds is not None:
        if len(args.seeds) % 2:
            parser.error("--seeds needs an even number of values")
        seed_pairs = list(zip(args.seeds[::2], args.seeds[1::2]))
    summary = run_pk(paths, out_dir, args.seed_a, args.seed_b, args.rounds, seed_pairs)
    print(json.dumps(summary["ranking"], indent=2))


if __name__ == "__main__":
    main()
