import ast
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.check_skeleton import SUBMISSION, check_skeleton


class SubmissionContractTests(unittest.TestCase):
    def test_course_skeleton_bytes(self) -> None:
        check_skeleton(SUBMISSION.read_bytes())

    def test_imports_use_only_course_libraries(self) -> None:
        tree = ast.parse(
            SUBMISSION.read_text(encoding="utf-8"), filename=str(SUBMISSION)
        )
        allowed = {"numpy", "pygame", "time"}

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = ["." * node.level + (node.module or "")]
            else:
                continue

            for module in modules:
                with self.subTest(line=node.lineno, module=module):
                    self.assertIn(module.partition(".")[0], allowed)

    def test_competition_can_import_a_single_file_and_play_either_color(self) -> None:
        referee = """
import sys
import numpy as np

sys.path.insert(0, ".")
from submission import best_move

board = np.array([[1, 1, 1, 1, 0, -1], [-1, -1, -1, -1, 0, 1]])
state = board, np.ones((2, 5), bool), np.ones((1, 6), bool)
for array in state:
    array.flags.writeable = False
for color in (1, -1):
    row, col = best_move(state, color)
    assert (row, col) in ((0, 4), (1, 4)), (color, row, col)
"""
        with TemporaryDirectory() as directory:
            shutil.copyfile(SUBMISSION, Path(directory) / "submission.py")
            subprocess.run(
                [sys.executable, "-I", "-c", referee],
                cwd=directory,
                stdout=subprocess.DEVNULL,
                check=True,
            )
