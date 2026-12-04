import shutil
import subprocess
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(shutil.which("git") and (REPO_ROOT / ".git").exists(), "requires a Git checkout")
class GitIgnoreTests(unittest.TestCase):
    def test_python_cache_files_are_ignored(self):
        for path in ("backend/tests/__pycache__/generated.txt", "backend/tests/generated.pyc"):
            with self.subTest(path=path):
                result = subprocess.run(
                    ["git", "check-ignore", "--no-index", "--", path],
                    cwd=REPO_ROOT, capture_output=True, text=True, check=True,
                )
                self.assertEqual(result.stdout.strip(), path)

    def test_python_source_file_remains_visible_to_git(self):
        result = subprocess.run(
            ["git", "check-ignore", "--no-index", "--", "backend/tests/test_gitignore.py"],
            cwd=REPO_ROOT, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1, result.stderr)

    def test_no_python_bytecode_is_tracked(self):
        result = subprocess.run(
            ["git", "ls-files", "--", ":(glob)**/*.pyc"],
            cwd=REPO_ROOT, capture_output=True, text=True, check=True,
        )
        self.assertEqual(result.stdout, "")
