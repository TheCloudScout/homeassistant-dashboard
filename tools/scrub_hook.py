#!/usr/bin/env python3
"""Claude Code hook: no git commit or push while the tree still holds private values.

.claude/settings.json runs this before every Bash command Claude wants to run (a PreToolUse hook). The
command arrives as JSON on stdin. Anything but a git commit or a git push passes straight through. For
those two, tools/scrub.py --check runs over the whole repo first. If it finds something, or can't run,
exit code 2 blocks the command and Claude gets the list, so it can fix the files and try again.

    echo '{"tool_input": {"command": "git commit -m test"}}' | python3 tools/scrub_hook.py; echo $?

It only guards what Claude does. A commit typed in a terminal doesn't pass through here.
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Sequence, Tuple

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
_ARG = r"""(?:"[^"]*"|'[^']*'|\S+)"""
# git, then any of its own options (-C dir, -c key=value, --no-pager, ...), then commit or push as the subcommand.
# So "cd repo && git -C . commit" counts, and "git stash push" or "git log --grep commit" don't.
GIT_PUBLISH = re.compile(
    r"(?:^|[\s;&|(`/])git"
    r"(?:\s+(?:(?:-C|-c|--git-dir|--work-tree|--namespace|--config-env)\s+" + _ARG + r"|-\S+))*"
    r"\s+(?:commit|push)(?![\w-])")


def publishes(command: str) -> bool:
    """True when the shell command holds a git commit or a git push."""
    return bool(GIT_PUBLISH.search(command))


def check(root: Path, scrub_args: Sequence[str] = ()) -> Tuple[bool, str]:
    """Run tools/scrub.py --check over root: (clean, what it printed)."""
    res = subprocess.run([sys.executable, str(TOOLS / "scrub.py"), "--check", str(root), *scrub_args],
                         capture_output=True, text=True)
    return res.returncode == 0, (res.stdout + res.stderr).strip()


def main(stdin=None, root: Path = ROOT, scrub_args: Sequence[str] = ()) -> int:
    try:
        command = json.load(stdin or sys.stdin)["tool_input"]["command"]
    except (ValueError, KeyError, TypeError):
        return 0
    if not isinstance(command, str) or not publishes(command):
        return 0
    # From here on it is a commit or a push: when the check can't run, that blocks too.
    try:
        clean, output = check(root, scrub_args)
    except OSError as e:
        clean, output = False, f"could not run tools/scrub.py: {e}"
    if clean:
        return 0
    print("Blocked by the scrub hook: nothing gets committed or pushed while tools/scrub.py --check is not clean.\n"
          f"{output}\n"
          "Replace the private values with placeholders (see tools/scrub.py and tools/scrub.example.json), "
          "then run the command again.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
