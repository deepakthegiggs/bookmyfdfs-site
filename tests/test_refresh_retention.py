"""Exercise the refresh failure fallback against a local, disposable Git remote."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "retain_refresh_data.sh"


class RefreshRetention(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.origin = root / "origin.git"
        self.runner = root / "runner"
        self.other = root / "other"
        self.git("init", "-q", "--bare", str(self.origin))
        self.git("init", "-q", str(self.runner))
        self.git("checkout", "-qb", "site-src", cwd=self.runner)
        self.git("remote", "add", "origin", str(self.origin), cwd=self.runner)
        self.write(self.runner, "data/offers.json", "old\n")
        self.write(self.runner, "overlay.py", "public\n")
        self.git("add", ".", cwd=self.runner)
        self.git("commit", "-qm", "baseline", cwd=self.runner)
        self.git("push", "-q", "origin", "site-src", cwd=self.runner)
        self.git("clone", "-qb", "site-src", str(self.origin), str(self.other))
        self.git("checkout", "-q", "--detach", cwd=self.runner)

    @staticmethod
    def git(*args, cwd=None):
        return subprocess.check_output(
            ["git", "-c", "user.name=QA", "-c", "user.email=qa@example.invalid", *args],
            cwd=cwd, text=True, stderr=subprocess.PIPE,
        ).strip()

    @staticmethod
    def write(root, name, value):
        f = root / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(value)

    def retain(self, ref="site-src"):
        env = dict(os.environ, GITHUB_RUN_ID="123", GITHUB_REF_NAME=ref,
                   GIT_AUTHOR_NAME="QA", GIT_AUTHOR_EMAIL="qa@example.invalid",
                   GIT_COMMITTER_NAME="QA", GIT_COMMITTER_EMAIL="qa@example.invalid")
        return subprocess.run(["sh", str(SCRIPT)], cwd=self.runner, env=env, capture_output=True, text=True)

    def remote(self, *args):
        return self.git("--git-dir", str(self.origin), *args)

    def test_dirty_runner_saves_only_allowlisted_files_over_newer_remote_commit(self):
        self.write(self.other, "new.txt", "concurrent source change\n")
        self.git("add", ".", cwd=self.other)
        self.git("commit", "-qm", "concurrent", cwd=self.other)
        self.git("push", "-q", "origin", "site-src", cwd=self.other)
        self.write(self.runner, "data/offers.json", "fresh\n")
        self.write(self.runner, "data/discover-spend.json", "ledger\n")
        self.write(self.runner, "overlay.py", "private overlay\n")
        self.write(self.runner, "private.txt", "never commit\n")
        self.git("add", "private.txt", cwd=self.runner)
        state = self.git("status", "--porcelain", cwd=self.runner)
        result = self.retain()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.remote("show", "site-src:data/offers.json"), "fresh")
        self.assertEqual(self.remote("show", "site-src:data/discover-spend.json"), "ledger")
        self.assertEqual(self.remote("show", "site-src:new.txt"), "concurrent source change")
        self.assertEqual(self.remote("show", "site-src:overlay.py"), "public")
        self.assertNotIn("private.txt", self.remote("ls-tree", "-r", "--name-only", "site-src"))
        self.assertEqual(self.git("status", "--porcelain", cwd=self.runner), state)

    def test_conflict_leaves_remote_refresh_untouched(self):
        self.write(self.other, "data/offers.json", "newer\n")
        self.git("commit", "-qam", "newer offers", cwd=self.other)
        self.git("push", "-q", "origin", "site-src", cwd=self.other)
        self.write(self.runner, "data/offers.json", "conflicting\n")
        result = self.retain()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.remote("show", "site-src:data/offers.json"), "newer")
        self.assertEqual((self.runner / "data/offers.json").read_text(), "conflicting\n")
        self.assertEqual(self.git("worktree", "list", "--porcelain", cwd=self.runner).count("worktree "), 1)

    def test_no_data_change_or_other_branch_never_pushes(self):
        before = self.remote("rev-parse", "site-src")
        self.assertEqual(self.retain().returncode, 0)
        self.assertNotEqual(self.retain("main").returncode, 0)
        self.assertEqual(self.remote("rev-parse", "site-src"), before)
