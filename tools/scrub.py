#!/usr/bin/env python3
"""Replace private details with placeholders before anything goes public.

Built-in rules catch private IPv4 addresses, home coordinates, e-mail addresses, credentials
in URLs and access tokens. Names and other literal values go in tools/scrub.local.json, which
git ignores, as {"real value": "placeholder"}. See tools/scrub.example.json.

    python3 tools/scrub.py --check .      list every private value still in the tree, exit 1 if any

Lines with a scrub:allow marker are skipped (test fixtures with made-up values).
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

LOCAL = Path(__file__).resolve().parent / "scrub.local.json"

RULES = [
    (re.compile(r"(\w+://)[^/\s:@]+:[^/\s@]+@"), r"\1<CREDENTIALS>@"),
    # Values after a secret-looking YAML/JSON key (password, api_key, token, ...), unless !secret, a placeholder,
    # null or a template. Only ':' keys, so Jinja like {% set token = ... %} stays.
    (re.compile(r"""((?:^|[{,])\s*(?:-\s+)?["']?[\w-]*(?:password|passwd|api_?key|apikey|secret|token|webhook_id)[\w-]*["']?\s*:\s*)"""
                r"""(["']?)(?!!secret\b|<|null\b|\{\{|~)([^\s"'#,}]{3,})""", re.I | re.M), r"\1\2<SECRET>"),
    (re.compile(r"([?&](?:token|access_token|api_?key|apikey|key|auth|authSig)=)(?!<)[^&\s\"'#]+", re.I), r"\1<SECRET>"),
    (re.compile(r"(\bBearer\s+)(?!<)[A-Za-z0-9._~+/=-]{8,}"), r"\1<TOKEN>"),
    (re.compile(r"\b[\w-]+\.(?:ui\.nabu\.casa|duckdns\.org)\b", re.I), "<REMOTE_HOST>"),
    (re.compile(r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
                r"|192\.168\.\d{1,3}\.\d{1,3})\b"), "<PRIVATE_IP>"),
    # IPv6: unique local (fc00::/7) and global unicast (2000::/3) addresses identify the home network.
    (re.compile(r"\b(?:f[cd][0-9a-f]{2}(?::[0-9a-f]{0,4}){2,7}|2[0-9a-f]{3}(?::[0-9a-f]{0,4}){3,7})\b", re.I), "<PRIVATE_IP>"),
    (re.compile(r"\b[0-9A-Fa-f]{2}(?:[:-][0-9A-Fa-f]{2}){5}\b"), "<MAC>"),
    # Coordinates: lat/lon/latitude/longitude keys, also prefixed (home_latitude), in YAML, JSON or a query string.
    (re.compile(r"""(?<![A-Za-z0-9])((?:[A-Za-z0-9]+_)*(?:latitude|lat)["']?\s*[:=]\s*)-?\d+(?:\.\d+)?(?![\d.])""", re.I), r"\1<LAT>"),
    (re.compile(r"""(?<![A-Za-z0-9])((?:[A-Za-z0-9]+_)*(?:longitude|lon|lng)["']?\s*[:=]\s*)-?\d+(?:\.\d+)?(?![\d.])""", re.I), r"\1<LON>"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"), "<EMAIL>"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"), "<TOKEN>"),
    # Personal playlists and accounts. Podcasts (spotify:show:) are public and stay.
    (re.compile(r"\b(spotify:(?:playlist|user):)[A-Za-z0-9._-]+"), r"\1<SPOTIFY_ID>"),
]
# Test fixtures need private-looking values; such lines carry this marker.
ALLOW_MARK = "scrub" + ":allow"
SKIP_DIRS = {".git", ".superpowers", "__pycache__", ".venv"}
BINARY_EXT = {".mp4", ".mov", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".blend", ".blend1", ".glb", ".pdf", ".pyc"}


def load_literals(path: Optional[Path]) -> Dict[str, str]:
    if path is None or not Path(path).is_file():
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def scrub_text(text: str, literals: Dict[str, str]) -> str:
    for real in sorted(literals, key=len, reverse=True):
        text = text.replace(real, literals[real])
    for pattern, repl in RULES:
        text = pattern.sub(repl, text)
    return text


def find_leaks(text: str, literals: Dict[str, str]) -> List[str]:
    leaks = []
    for real in literals:
        leaks += [m.group(0) for m in re.finditer(re.escape(real), text, re.IGNORECASE)]
    for pattern, _ in RULES:
        leaks += [m.group(0) for m in pattern.finditer(text)]
    return leaks


def check_tree(root: Path, literals: Dict[str, str], literals_file: Optional[Path] = None) -> List[str]:
    skip = {LOCAL.resolve()} | ({Path(literals_file).resolve()} if literals_file else set())
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in sorted(filenames):
            p = Path(dirpath) / name
            if p.suffix.lower() in BINARY_EXT or ".local." in name or p.resolve() in skip:
                continue
            try:
                lines = p.read_text(encoding="utf-8").splitlines()
            except (UnicodeDecodeError, OSError):
                continue
            for no, line in enumerate(lines, 1):
                if ALLOW_MARK in line:
                    continue
                for leak in find_leaks(line, literals):
                    found.append(f"{p.relative_to(root)}:{no}: {leak}")
    return found


def literals_or_exit(path: Path, no_literals: bool, prog: str) -> Optional[Dict[str, str]]:
    """The literals, or None (after an error message) when the file is missing and --no-literals wasn't given.
    Without its literals file the scrubber can't know names or the town, so it must not report a clean tree."""
    if no_literals:
        return {}
    if not Path(path).is_file():
        print(f"{prog}: literals file {path} not found. Copy tools/scrub.example.json to tools/scrub.local.json "
              "and fill it in, or pass --no-literals to run the built-in rules only.", file=sys.stderr)
        return None
    return load_literals(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", type=Path, required=True, metavar="DIR")
    ap.add_argument("--literals", type=Path, default=LOCAL)
    ap.add_argument("--no-literals", action="store_true", help="run the built-in rules only")
    a = ap.parse_args(argv)
    literals = literals_or_exit(a.literals, a.no_literals, "scrub")
    if literals is None:
        return 2
    found = check_tree(a.check, literals, a.literals)
    print("\n".join(found) if found else "scrub: no private values found")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
