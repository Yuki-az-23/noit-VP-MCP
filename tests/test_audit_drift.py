from __future__ import annotations

import os
import subprocess
import time

import pytest
from conftest import make_manifest, make_piece

from noit_documenting_data_flow.audit import audit_diagrams, last_change_ts


def _make_src(tmp_path, rel="src/handler.py", age_seconds=100):
    src = tmp_path / rel
    src.parent.mkdir(parents=True, exist_ok=True)
    src.write_text("def f(): pass\n")
    t = time.time() - age_seconds
    os.utime(src, (t, t))
    return src


def test_last_change_ts_falls_back_to_mtime(tmp_path):
    f = tmp_path / "a.py"
    f.write_text("x = 1")
    os.utime(f, (1000000, 1000000))
    assert last_change_ts(f, tmp_path) == 1000000


def test_last_change_ts_missing_file_is_none(tmp_path):
    assert last_change_ts(tmp_path / "ghost.py", tmp_path) is None


def test_last_change_ts_uses_git_commit_time(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    f = tmp_path / "a.py"
    f.write_text("x = 1")
    subprocess.run(["git", "add", "a.py"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "add"],
        cwd=tmp_path,
        check=True,
    )
    os.utime(f, (1000000, 1000000))  # mtime lies; git commit time should win
    ts = last_change_ts(f, tmp_path)
    assert ts is not None and ts > 1000000


def test_audit_clean_project_scores_100(tmp_path):
    diagrams = tmp_path / "docs" / "architecture" / "diagrams"
    _make_src(tmp_path)  # source older than the piece we write now
    make_piece(diagrams, "01-handler.md", "src/handler.py")
    manifest = make_manifest(diagrams, ["01-handler.md"])
    report = audit_diagrams(manifest, diagrams, tmp_path)
    assert report.findings == []
    assert report.total_pieces == 1
    assert report.score == 100


def test_audit_flags_missing_source(tmp_path):
    diagrams = tmp_path / "docs" / "architecture" / "diagrams"
    make_piece(diagrams, "01-gone.md", "src/deleted.py")
    manifest = make_manifest(diagrams, ["01-gone.md"])
    report = audit_diagrams(manifest, diagrams, tmp_path)
    assert [f.kind for f in report.findings] == ["missing_source"]
    assert report.score == 85


def test_audit_flags_stale_piece(tmp_path):
    diagrams = tmp_path / "docs" / "architecture" / "diagrams"
    _make_src(tmp_path, age_seconds=0)  # source touched "now"
    piece = make_piece(diagrams, "01-handler.md", "src/handler.py")
    t = time.time() - 1000
    os.utime(piece, (t, t))  # piece is older
    manifest = make_manifest(diagrams, ["01-handler.md"])
    report = audit_diagrams(manifest, diagrams, tmp_path)
    assert [f.kind for f in report.findings] == ["stale"]
    assert "src/handler.py" in report.findings[0].detail


def test_audit_flags_manifest_entry_without_file(tmp_path):
    diagrams = tmp_path / "docs" / "architecture" / "diagrams"
    manifest = make_manifest(diagrams, ["01-phantom.md"])
    report = audit_diagrams(manifest, diagrams, tmp_path)
    assert [f.kind for f in report.findings] == ["missing_file"]


def test_audit_flags_unregistered_piece_but_ignores_template(tmp_path):
    diagrams = tmp_path / "docs" / "architecture" / "diagrams"
    _make_src(tmp_path)
    make_piece(diagrams, "01-handler.md", "src/handler.py")
    make_piece(diagrams, "02-orphan.md", "src/handler.py")
    make_piece(diagrams, "00-template.md", "src/handler.py")  # never flagged
    manifest = make_manifest(diagrams, ["01-handler.md"])
    report = audit_diagrams(manifest, diagrams, tmp_path)
    assert [f.kind for f in report.findings] == ["unregistered"]
    assert report.findings[0].piece == "02-orphan.md"


def test_audit_flags_piece_without_source_ref(tmp_path):
    diagrams = tmp_path / "docs" / "architecture" / "diagrams"
    diagrams.mkdir(parents=True)
    (diagrams / "01-vague.md").write_text(
        '# Vague\n\nNo path here.\n\n```mermaid\ngraph LR\n    hub["⚙️ f()"]:::hub\n```\n',
        encoding="utf-8",
    )
    manifest = make_manifest(diagrams, ["01-vague.md"])
    report = audit_diagrams(manifest, diagrams, tmp_path)
    assert [f.kind for f in report.findings] == ["no_source_ref"]


def test_audit_ignores_template_even_when_registered(tmp_path):
    """00-template.md is never audited or flagged, even if init left it in the manifest."""
    diagrams = tmp_path / "docs" / "architecture" / "diagrams"
    diagrams.mkdir(parents=True)
    _make_src(tmp_path)
    # Template has a placeholder hub path (src/path/to/module.py) that would flag
    # missing_source if audited — it must be skipped entirely.
    (diagrams / "00-template.md").write_text(
        '# Template\n\n```mermaid\ngraph LR\n    hub["⚙️ FUNCTION_NAME<br/>src/path/to/module.py"]:::hub\n```\n',
        encoding="utf-8",
    )
    make_piece(diagrams, "01-handler.md", "src/handler.py")
    manifest = make_manifest(diagrams, ["00-template.md", "01-handler.md"])
    report = audit_diagrams(manifest, diagrams, tmp_path)
    assert report.findings == []
    assert report.total_pieces == 1  # template not counted
    assert report.score == 100


def _git(repo, *args):
    who = ["-c", "user.email=t@t", "-c", "user.name=t"]
    subprocess.run(["git", *who, *args], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def pr(tmp_path):
    """A repo on a `pr` branch cut from `base`, with one documented source file."""
    diagrams = tmp_path / "docs" / "architecture" / "diagrams"
    src = _make_src(tmp_path, age_seconds=0)
    piece = make_piece(diagrams, "01-handler.md", "src/handler.py")
    manifest = make_manifest(diagrams, ["01-handler.md"])
    _git(tmp_path, "init", "-q", "-b", "base")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-qm", "base")
    _git(tmp_path, "checkout", "-qb", "pr")

    def kinds(base="base"):
        report = audit_diagrams(manifest, diagrams, tmp_path, base)
        return [f.kind for f in report.findings]

    return tmp_path, src, piece, kinds


def test_base_flags_source_changed_without_its_piece(pr):
    repo, src, piece, kinds = pr
    assert kinds() == []
    src.write_text("def f(): return 2\n")
    assert kinds() == ["stale_pr"]  # uncommitted
    _git(repo, "commit", "-qam", "change")
    assert kinds() == ["stale_pr"]  # committed, and reported once
    piece.write_text(piece.read_text() + "\nUpdated.\n")
    assert "stale_pr" not in kinds()


def test_base_ignores_changes_made_on_the_base_branch(pr):
    repo, src, _, kinds = pr
    _git(repo, "checkout", "-q", "base")
    src.write_text("def f(): return 3\n")
    _git(repo, "commit", "-qam", "someone else")
    _git(repo, "checkout", "-q", "pr")
    assert "stale_pr" not in kinds()


def test_base_accepts_a_new_piece_that_is_not_added_yet(pr):
    repo, src, piece, kinds = pr
    _git(repo, "rm", "-q", "--cached", str(piece))
    _git(repo, "commit", "-qm", "untrack")
    _git(repo, "branch", "-f", "base")
    src.write_text("def f(): return 2\n")
    assert "stale_pr" not in kinds()


def test_unknown_base_is_an_error_not_a_clean_report(pr):
    with pytest.raises(ValueError, match="Cannot compare with 'nope'"):
        pr[3]("nope")


def test_front_matter_source_is_used_when_the_hub_has_none(tmp_path):
    piece = make_piece(tmp_path, "01-a.md", "no path here")
    piece.write_text("---\nsource: src/gone.py\n---\n" + piece.read_text())
    report = audit_diagrams(make_manifest(tmp_path, ["01-a.md"]), tmp_path, tmp_path)
    assert [f.kind for f in report.findings] == ["missing_source"]
