#!/usr/bin/env python3
"""Keep the rendered media out of git, but never lose it.

The videos, pictures and Blender scenes live in a separate folder (my OneDrive) with the
same layout as this repo. media-manifest.tsv lists every file with its size and SHA-256,
so a copy can always be checked against what the repo expects.

    python3 tools/media.py push      copy media from the repo to the media folder, verify, write the manifest
    python3 tools/media.py verify    check the media folder against the manifest
    python3 tools/media.py pull      copy everything back into the repo (to render, preview or deploy)
    python3 tools/media.py prune     delete local copies that are safely in the media folder

Set HA_MEDIA_ROOT or pass --dest to use another folder. Only the standard library is used.
"""
import argparse
import fnmatch
import hashlib
import os
import posixpath
import shutil
import sys
from pathlib import Path
from typing import List, NamedTuple, Tuple

MEDIA_EXT = frozenset({".mp4", ".mov", ".png", ".jpg", ".jpeg", ".webp", ".gif",
                       ".blend", ".blend1", ".glb", ".pdf"})
# Published with the repo, so not treated as media: everything below these globs...
ALLOWLIST = ("docs/screenshots/*", "docs/tour/*")
# ...and the files directly inside these folders (the original 2D card and its artwork).
# Subfolders are not included, so the 3D world in www/house/world stays media.
PUBLISHED_DIRS = frozenset({"www/house", "stills", "art/masters", "art/overlays",
                            "art/sources", "art/sources/kliko"})
SKIP_DIRS = {".git", "__pycache__", ".venv", ".superpowers"}
# Kept, but parked under _superseded/ in the media folder.
SUPERSEDED = ("previews/world-review/Camera viewpoint*.blend", "*.blend1")
DEFAULT_DEST = Path.home() / "Library/CloudStorage/OneDrive-Personal/Home Assistant"
HEADER = "path\tbytes\tsha256\tlocation"


class Entry(NamedTuple):
    path: str
    size: int
    sha256: str
    location: str  # "main" or "_superseded"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _matches(rel: str, globs) -> bool:
    return any(fnmatch.fnmatch(rel, g) for g in globs)


def is_published(rel: str) -> bool:
    """True for media that is committed to git instead of kept in the media folder."""
    return _matches(rel, ALLOWLIST) or posixpath.dirname(rel) in PUBLISHED_DIRS


def find_media(repo: Path) -> List[str]:
    found = []
    for dirpath, dirnames, filenames in os.walk(repo):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if Path(name).suffix.lower() not in MEDIA_EXT:
                continue
            rel = (Path(dirpath) / name).relative_to(repo).as_posix()
            if not is_published(rel):
                found.append(rel)
    return sorted(found)


def stored_at(dest: Path, e: Entry) -> Path:
    return dest / e.path if e.location == "main" else dest / e.location / e.path


def write_manifest(path: Path, entries) -> None:
    lines = [HEADER] + [f"{e.path}\t{e.size}\t{e.sha256}\t{e.location}" for e in sorted(entries)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def read_manifest(path: Path) -> List[Entry]:
    rows = path.read_text(encoding="utf-8").splitlines()
    if not rows or rows[0] != HEADER:
        raise SystemExit(f"{path}: not a media manifest")
    out = []
    for row in rows[1:]:
        if row.strip():
            p, size, digest, loc = row.split("\t")
            out.append(Entry(p, int(size), digest, loc))
    return out


def _same(p: Path, size: int, digest: str) -> bool:
    return p.is_file() and p.stat().st_size == size and sha256(p) == digest


def push(repo: Path, dest: Path, manifest: Path, forget_missing: bool = False) -> List[Entry]:
    """Copy local media to dest and update the manifest. Entries whose local file is gone (pruned, or
    never pulled) stay in the manifest unless forget_missing is set, so a push never shrinks the index."""
    entries, copied = [], 0
    found = find_media(repo)
    if manifest.is_file() and not forget_missing:
        present = set(found)
        kept = [e for e in read_manifest(manifest) if e.path not in present]
        for e in kept:
            if not _same(stored_at(dest, e), e.size, e.sha256):
                print(f"push: warning, {e.path} is neither local nor intact in {dest}", file=sys.stderr)
        entries += kept
    for rel in found:
        src = repo / rel
        e = Entry(rel, src.stat().st_size, sha256(src),
                  "_superseded" if _matches(rel, SUPERSEDED) else "main")
        target = stored_at(dest, e)
        if not _same(target, e.size, e.sha256):
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
            copied += 1
            if not _same(target, e.size, e.sha256):
                raise SystemExit(f"copy of {rel} does not match the original")
        entries.append(e)
    write_manifest(manifest, entries)
    print(f"push: {len(entries)} files in manifest, {copied} copied to {dest}")
    return entries


def verify(dest: Path, manifest: Path) -> List[str]:
    problems = []
    for e in read_manifest(manifest):
        p = stored_at(dest, e)
        if not p.is_file():
            problems.append(f"missing: {e.path}")
        elif not _same(p, e.size, e.sha256):
            problems.append(f"differs: {e.path}")
    return problems


def pull(repo: Path, dest: Path, manifest: Path) -> int:
    restored = 0
    for e in read_manifest(manifest):
        if e.location != "main" or _same(repo / e.path, e.size, e.sha256):
            continue
        (repo / e.path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(stored_at(dest, e), repo / e.path)
        restored += 1
    print(f"pull: {restored} files restored into {repo}")
    return restored


def prune(repo: Path, dest: Path, manifest: Path, keep) -> Tuple[List[str], List[str]]:
    """Delete local media only when the media folder holds an identical copy."""
    deleted, skipped = [], []
    listed = set()
    for e in read_manifest(manifest):
        listed.add(e.path)
        local = repo / e.path
        if _matches(e.path, keep) or not local.is_file():
            continue
        if _same(local, e.size, e.sha256) and _same(stored_at(dest, e), e.size, e.sha256):
            local.unlink()
            deleted.append(e.path)
        else:
            skipped.append(e.path)
    skipped += [rel for rel in find_media(repo) if rel not in listed and not _matches(rel, keep)]
    return deleted, skipped


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["push", "verify", "pull", "prune"])
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--dest", type=Path, default=Path(os.environ.get("HA_MEDIA_ROOT", DEFAULT_DEST)))
    ap.add_argument("--manifest", type=Path)
    ap.add_argument("--keep", nargs="*", default=[], help="globs prune leaves alone")
    ap.add_argument("--forget-missing", action="store_true", help="push: drop manifest entries without a local file")
    a = ap.parse_args(argv)
    manifest = a.manifest or a.repo / "media-manifest.tsv"
    if a.command == "push":
        push(a.repo, a.dest, manifest, a.forget_missing)
    elif a.command == "verify":
        problems = verify(a.dest, manifest)
        print("\n".join(problems) or f"verify: all {len(read_manifest(manifest))} files present and intact")
        return 1 if problems else 0
    elif a.command == "pull":
        pull(a.repo, a.dest, manifest)
    else:
        deleted, skipped = prune(a.repo, a.dest, manifest, a.keep)
        print(f"prune: {len(deleted)} local files deleted")
        for rel in skipped:
            print(f"  kept (not safely copied): {rel}")
        return 1 if skipped else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
