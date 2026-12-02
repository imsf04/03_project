import io
import subprocess
import sys
import unittest
from contextlib import chdir, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools import quality


class QualityGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(chdir(self.root))
        self.enterContext(redirect_stdout(io.StringIO()))
        for path in quality.SNAPSHOT:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture")
        marker = "#" * 75
        quality.SOURCE.write_text(
            "\n".join(
                [
                    marker,
                    "one",
                    marker,
                    "gap",
                    marker,
                    "two",
                    marker,
                    marker,
                    "three",
                    marker,
                ]
            )
        )
        (Path(".metrics") / "mutate").mkdir(parents=True)
        self.reports()

    def reports(
        self, score: float = 9.9, duplicates: str = "[]", status: str = "KILLED"
    ) -> None:
        entries = []
        outcomes = []
        for path in quality.SOURCES:
            module = ".".join(path.with_suffix("").parts)
            entries.append(f'{{:namespace "{module}" :crap {score}}}')
            (Path(".metrics/mutate") / f"{module}.edn").write_text(
                f'{{:source "{path}" :namespace "{module}" :forms [{{:sites 1}}]}}'
            )
            outcomes.append(f"{status}  {path}:2 change")
        Path(".metrics/crap.edn").write_text("{:entries [" + " ".join(entries) + "]}")
        Path(".metrics/dry.edn").write_text("{:candidates " + duplicates + "}")
        Path(".metrics/mutation.log").write_text("\n".join(outcomes) + "\n")

    def test_whole_file_thresholds_and_all_three_sources(self) -> None:
        self.assertEqual(quality.check_reports(), 0)
        for score, duplicates, status in (
            (10, "[]", "KILLED"),
            (9.9, "[{}]", "KILLED"),
            (9.9, "[]", "SURVIVED"),
            (9.9, "[]", "UNCOVERED"),
        ):
            with self.subTest(score=score, duplicates=duplicates, status=status):
                self.reports(score, duplicates, status)
                self.assertEqual(quality.check_reports(), 1)
        self.reports()
        Path(".metrics/crap.edn").write_text("{:entries []}")
        with self.assertRaises(ValueError):
            quality.check_reports()

    def test_report_attributes_each_score_and_editable_summary_to_its_source(
        self,
    ) -> None:
        paths = list(quality.SOURCES)
        entries = [
            f'{{:namespace "{".".join(path.with_suffix("").parts)}" :crap {score}}}'
            for score, path in enumerate(paths, 1)
        ]
        Path(".metrics/crap.edn").write_text("{:entries [" + " ".join(entries) + "]}")
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(quality.check_reports(), 0)
        summary = output.getvalue().splitlines()
        for score, path in enumerate(paths, 1):
            self.assertIn(
                f"{path}: CRAP max={score}, mutations={{'KILLED': 1}}", summary
            )
        course_report = summary.index("gomoku.py: CRAP max=1, mutations={'KILLED': 1}")
        self.assertEqual(summary[course_report + 1], "Editable regions: {'KILLED': 1}")

    def test_nested_methods_count_toward_their_source_file(self) -> None:
        Path(".metrics/mutate/gomoku.Node.edn").write_text(
            '{:source "gomoku.py" :namespace "gomoku.Node" :forms [{:sites 1}]}'
        )
        self.assertEqual(
            quality.namespace_sites(quality.SOURCE),
            {"gomoku": 1, "gomoku.Node": 1},
        )
        with Path(".metrics/mutation.log").open("a") as log:
            log.write("KILLED gomoku.py:6 change\n")
        crap = Path(".metrics/crap.edn")
        crap.write_text(
            crap.read_text().replace(
                ":entries [", ':entries [{:namespace "gomoku.Node" :crap 10} '
            )
        )
        self.assertEqual(quality.check_reports(), 1)

    def test_only_lines_between_the_three_marker_pairs_appear_in_editable_counts(
        self,
    ) -> None:
        self.assertEqual(quality.editable_lines(), {2, 6, 9})
        report = Path(".metrics/mutation.log").read_text()
        for path in quality.SOURCES:
            total, subset = quality.mutation_counts(report, path, 1)
            self.assertEqual(dict(total), {"KILLED": 1})
            self.assertEqual(
                dict(subset), {"KILLED": 1} if path == quality.SOURCE else {}
            )
        quality.SOURCE.write_text("no boundaries")
        with self.assertRaises(ValueError):
            quality.editable_lines()

    def test_missing_or_incomplete_mutation_rows_fail(self) -> None:
        path = quality.SOURCE
        for report in ("", f"KILLED {path}:1 x\nSURVIVED {path}:2 y"):
            with self.assertRaises(ValueError):
                quality.mutation_counts(report, path, 1)

    def test_commands_cover_all_files_and_fail_on_broken_tools(self) -> None:
        success = subprocess.CompletedProcess([], 0)
        with patch("tools.quality.subprocess.run", return_value=success) as run:
            quality.run_metrics(7)
        calls = run.call_args_list
        self.assertEqual(
            [c.args[0][0] for c in calls],
            ["coverage", "coverage", "crapper", "dryer", "mutator"],
        )
        for call in calls[:-1]:
            self.assertTrue(call.kwargs["check"])
        for call in calls[2:]:
            self.assertTrue(set(quality.SOURCES) <= set(call.args[0]))
        self.assertIn("0.8", calls[3].args[0])
        self.assertIn("7", calls[4].args[0])
        self.assertIn("--mutate-all", calls[4].args[0])
        for code in (3, 2, 7):
            with patch(
                "tools.quality.subprocess.run",
                side_effect=[success] * 4 + [subprocess.CompletedProcess([], code)],
            ):
                if code == 3:
                    quality.run_metrics(2)
                else:
                    with self.assertRaises(subprocess.CalledProcessError):
                        quality.run_metrics(2)

    def test_entry_point_publishes_reports_only_from_its_isolated_source_copy(
        self,
    ) -> None:
        (self.root / "tests").mkdir()
        (self.root / "tests/example.py").write_text("test fixture")
        (self.root / "target/coverage").mkdir(parents=True)

        def run_fixture(workers: int) -> None:
            self.assertEqual(workers, 4)
            self.assertNotEqual(Path.cwd(), self.root)
            for path in quality.SNAPSHOT:
                self.assertEqual(path.read_bytes(), (self.root / path).read_bytes())
            self.assertEqual(Path("tests/example.py").read_text(), "test fixture")
            Path(".metrics/mutate").mkdir(parents=True)
            self.reports()
            Path("target/coverage").mkdir(parents=True)
            Path("target/coverage/example").write_text("ran")
            quality.SOURCE.write_text("modified snapshot")

        src = self.root / "tools/quality.py"
        with (
            patch.object(quality, "__file__", str(src)),
            patch.object(sys, "argv", ["quality"]),
            patch.object(quality, "run_metrics", side_effect=run_fixture),
            patch.object(quality, "check_reports", return_value=1),
        ):
            self.assertEqual(quality.main(), 1)
        self.assertEqual(Path("target/coverage/example").read_text(), "ran")
        self.assertEqual(quality.editable_lines(), {2, 6, 9})
