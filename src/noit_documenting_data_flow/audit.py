#!/usr/bin/env python3
"""
Drift audit - measures how in-sync diagram pieces are with the code they document.

Inspired by loop-engineering's Loop Ready score: one number (10-100) that a human
CI gate or an agent loop can act on. Report-only by design (L1); enforcement is
the caller's choice via --fail-under (L2) or an agent loop (L3).
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .generator import parse_piece

HUB_LABEL_RE = re.compile(r'"([^"]*)"\]\s*:::hub')

# Points each kind of drift costs. A diagram pointing at deleted code is a lie;
# a missing manifest line is merely unfinished bookkeeping.
DEDUCTIONS = {
    "missing_file": 20,  # manifest lists a piece that is not on disk
    "missing_source": 15,  # hub references a source file that is gone
    "stale": 10,  # source changed after the piece was last touched
    "stale_pr": 10,  # source changed since the base ref while the piece did not
    "unregistered": 10,  # piece on disk but absent from the manifest
    "no_source_ref": 5,  # neither the front matter nor the hub label names a source
}


@dataclass
class Finding:
    kind: str
    piece: str
    detail: str


@dataclass
class StalePiece:
    file: str
    path: str
    source: str
    source_removed: bool
    mermaid: str


@dataclass
class AuditReport:
    findings: list[Finding]
    total_pieces: int
    score: int

    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "total_pieces": self.total_pieces,
            "findings": [
                {"kind": f.kind, "piece": f.piece, "detail": f.detail} for f in self.findings
            ],
        }


def extract_source_path(mermaid: str) -> str | None:
    """Pull the documented source path out of the hub node label.

    Convention: hub["⚙️ TITLE<br/>src/path/to/file.py"]:::hub — the text after
    the last <br/> is the path. Returns None if absent or not path-like.
    """
    m = HUB_LABEL_RE.search(mermaid)
    if not m or "<br/>" not in m.group(1):
        return None
    candidate = m.group(1).rsplit("<br/>", 1)[1].strip()
    return candidate if "/" in candidate else None


def compute_score(total_pieces: int, findings: list[Finding]) -> int:
    """Docs Sync Score: 100 minus per-finding deductions, clamped to [10, 100]."""
    if total_pieces == 0:
        return 10
    score = 100 - sum(DEDUCTIONS.get(f.kind, 5) for f in findings)
    return max(10, min(100, score))


def last_change_ts(path: Path, repo_root: Path) -> float | None:
    """Last-commit timestamp from git; mtime fallback outside a repo or for untracked files."""
    try:
        rel = path.relative_to(repo_root)
        out = subprocess.run(
            ["git", "log", "-1", "--format=%ct", "--", str(rel)],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
        if out.returncode == 0 and out.stdout.strip():
            return float(out.stdout.strip())
    except (OSError, ValueError):
        pass
    return path.stat().st_mtime if path.exists() else None


def changed_since(base_ref: str, repo_root: Path) -> set[Path]:
    """Files changed since the current branch left base_ref, including uncommitted ones."""
    changed: set[Path] = set()
    for cmd in (
        [
            "git",
            "diff",
            "--name-only",
            "--no-renames",
            "-z",
            "--relative",
            "--merge-base",
            base_ref,
            "--",
        ],
        ["git", "ls-files", "-z", "--others", "--exclude-standard"],
    ):
        out = subprocess.run(cmd, cwd=repo_root, capture_output=True, text=True, check=False)
        if out.returncode != 0:
            raise ValueError(f"Cannot compare with '{base_ref}': {out.stderr.strip()}")
        changed.update(repo_root / name for name in out.stdout.split("\0") if name)
    return changed


def documented_source(piece: dict) -> str | None:
    """The source file a piece describes: its front matter first, then its hub label."""
    return piece["meta"].get("source") or extract_source_path(piece["mermaid"])


def _audited_entries(manifest: dict) -> list[dict]:
    # 00-template.md is the scaffold users copy — never audited, never counted.
    return [e for e in manifest.get("diagrams") or [] if e.get("file") != "00-template.md"]


def stale_since(
    base_ref: str, manifest: dict, diagrams_dir: Path, repo_root: Path
) -> list[StalePiece]:
    """Pieces left untouched while their source changed since the branch left base_ref."""
    changed = changed_since(base_ref, repo_root)
    stale = []
    for entry in _audited_entries(manifest):
        path = diagrams_dir / entry["file"]
        if path in changed or not path.exists():
            continue
        try:
            piece = parse_piece(path)
        except ValueError:
            continue  # audit and validate report unreadable pieces
        source = documented_source(piece)
        if source and repo_root / source in changed:
            stale.append(
                StalePiece(
                    file=entry["file"],
                    path=path.relative_to(repo_root).as_posix(),
                    source=source,
                    source_removed=not (repo_root / source).exists(),
                    mermaid=piece["mermaid"],
                )
            )
    return stale


def audit_diagrams(
    manifest: dict, diagrams_dir: Path, repo_root: Path, base_ref: str | None = None
) -> AuditReport:
    """Compare every registered piece against the source file it documents.

    With base_ref, also report pieces left untouched while their source changed since then.
    """
    stale = stale_since(base_ref, manifest, diagrams_dir, repo_root) if base_ref else []
    stale_files = {s.file for s in stale}
    findings: list[Finding] = []
    entries = _audited_entries(manifest)
    registered = {e["file"] for e in entries}

    for entry in entries:
        piece_path = diagrams_dir / entry["file"]
        if not piece_path.exists():
            findings.append(
                Finding("missing_file", entry["file"], "listed in manifest but not on disk")
            )
            continue
        try:
            piece = parse_piece(piece_path)
        except ValueError as e:
            findings.append(Finding("no_source_ref", entry["file"], str(e)))
            continue
        src = documented_source(piece)
        if src is None:
            findings.append(
                Finding(
                    "no_source_ref", entry["file"], "no source in the front matter or the hub label"
                )
            )
            continue
        src_path = repo_root / src
        if not src_path.exists():
            findings.append(
                Finding("missing_source", entry["file"], f"documented source not found: {src}")
            )
            continue
        if entry["file"] in stale_files:
            findings.append(
                Finding(
                    "stale_pr", entry["file"], f"{src} changed since {base_ref}, this piece did not"
                )
            )
            continue
        src_ts = last_change_ts(src_path, repo_root)
        piece_ts = last_change_ts(piece_path, repo_root)
        if src_ts is not None and piece_ts is not None and src_ts > piece_ts:
            findings.append(
                Finding("stale", entry["file"], f"{src} changed after this piece was last updated")
            )

    for path in sorted(diagrams_dir.glob("[0-9][0-9]-*.md")):
        if path.name != "00-template.md" and path.name not in registered:
            findings.append(
                Finding("unregistered", path.name, "piece on disk but not in rollup.manifest.yml")
            )

    total = len(entries)
    return AuditReport(findings=findings, total_pieces=total, score=compute_score(total, findings))
