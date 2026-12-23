import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import scrub_hook  # noqa: E402


def run_hook(command, root):
    """Feed the hook what Claude Code sends for a Bash command: (exit code, stderr)."""
    payload = io.StringIO(json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}))
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        code = scrub_hook.main(payload, Path(root), ["--no-literals"])
    return code, err.getvalue()


class PublishesTests(unittest.TestCase):
    def test_commit_and_push(self):
        for command in ("git commit -m x",
                        "git push origin main",
                        "cd /repo && git add a.yaml && git commit -q -F - <<'EOF'\nIt's a message\nEOF",
                        "git -C /some/repo commit -m x",
                        "git -C '/my repo' push",
                        "git -c user.name=x --no-pager commit --amend",
                        "git --git-dir=/x/.git push",
                        "/usr/bin/git push",
                        "true; git push"):
            self.assertTrue(scrub_hook.publishes(command), command)

    def test_other_commands(self):
        for command in ("git status",
                        "git stash push",
                        "git log --grep commit",
                        "git commit-tree abc",
                        "gitcommit",
                        "echo legit commit",
                        "ls tools",
                        ""):
            self.assertFalse(scrub_hook.publishes(command), command)


class HookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "clean.yaml").write_text("host: <HA_HOST>\n", encoding="utf-8")

    def leak(self):
        (self.root / "leak.yaml").write_text("host: 192.168.1.50\n", encoding="utf-8")  # scrub:allow

    def test_clean_tree_passes(self):
        self.assertEqual(run_hook("git commit -m x", self.root), (0, ""))

    def test_private_value_blocks_commit_and_push(self):
        self.leak()
        for command in ("git commit -m x", "cd . && git push"):
            code, err = run_hook(command, self.root)
            self.assertEqual(code, 2, command)
            self.assertIn("leak.yaml:1", err)

    def test_other_commands_pass_even_with_a_leak(self):
        self.leak()
        self.assertEqual(run_hook("git status", self.root), (0, ""))

    def test_no_command_passes(self):
        self.assertEqual(scrub_hook.main(io.StringIO("not json"), self.root), 0)
        self.assertEqual(scrub_hook.main(io.StringIO('{"tool_input": {}}'), self.root), 0)

    def test_check_that_cannot_run_blocks(self):
        # A literals file that doesn't exist: scrub.py refuses to call the tree clean.
        payload = io.StringIO(json.dumps({"tool_input": {"command": "git push"}}))
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = scrub_hook.main(payload, self.root, ["--literals", str(self.root / "missing.json")])
        self.assertEqual(code, 2)
        self.assertIn("not found", err.getvalue())


if __name__ == "__main__":
    unittest.main()
