import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from conftest import make_piece

from noit_documenting_data_flow import cli
from noit_documenting_data_flow.audit import StalePiece
from noit_documenting_data_flow.pr_comment import MARKER, render_comment

SCRIPT = Path(__file__).parent.parent / "scripts" / "pr-comment.sh"


def git(*args):
    who = ["-c", "user.email=t@t", "-c", "user.name=t"]
    subprocess.run(["git", *who, *args], check=True, capture_output=True)


@pytest.fixture
def pr(project):
    """An init project on a branch cut from origin/main, with two documented files."""
    diagrams = project / "docs/architecture/diagrams"
    manifest_path = diagrams / "rollup.manifest.yml"
    manifest = yaml.safe_load(manifest_path.read_text())
    (project / "src").mkdir()
    for name in ("01-a", "02-b"):
        (project / f"src/{name}.py").write_text(f"{name} = 1\n" * 20)
        make_piece(diagrams, f"{name}.md", f"src/{name}.py")
        manifest["diagrams"].append({"file": f"{name}.md", "group": "ops"})
    manifest_path.write_text(yaml.dump(manifest))
    git("init", "-q", "-b", "pr")
    git("add", ".")
    git("commit", "-qm", "base")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    return project


def check(monkeypatch, capsys, *args):
    capsys.readouterr()
    monkeypatch.setattr(sys, "argv", ["noit-diagram-rollup", "check", *args])
    return cli.main(), capsys.readouterr().out


def test_check_names_only_the_diagram_left_behind(pr, monkeypatch, capsys):
    assert check(monkeypatch, capsys, "--base", "origin/main", "--fail")[0] == 0

    (pr / "src/01-a.py").write_text("changed\n")
    code, out = check(monkeypatch, capsys, "--base", "origin/main")
    assert code == 0
    assert out.startswith(MARKER)
    assert "It changes `src/01-a.py`; **`docs/architecture/diagrams/01-a.md`**" in out
    assert "```mermaid\ngraph LR" in out
    assert "02-b" not in out
    assert check(monkeypatch, capsys, "--base", "origin/main", "--fail")[0] == 1


def test_check_notices_a_renamed_source(pr, monkeypatch, capsys):
    git("mv", "src/01-a.py", "src/new.py")
    _, out = check(monkeypatch, capsys, "--base", "origin/main")
    assert "It removes `src/01-a.py`" in out


def test_comment_drops_diagrams_that_do_not_fit():
    stale = [StalePiece(f"{i}.md", f"d/{i}.md", "a.py", False, "x" * 25_000) for i in range(4)]
    comment = render_comment(stale)
    assert len(comment) < 65_536
    assert comment.count("```mermaid") == 2
    assert "d/3.md" in comment


@pytest.fixture
def action(pr, tmp_path_factory, monkeypatch):
    """Run the action's script with a fake `gh` that records what it was asked to do."""
    tmp = tmp_path_factory.mktemp("runner")
    (tmp / "noit/bin").mkdir(parents=True)
    tool = tmp / "noit/bin/noit-diagram-rollup"
    tool.write_text(
        f"#!{sys.executable}\nimport sys\n"
        "from noit_documenting_data_flow.cli import main\nsys.exit(main())\n"
    )
    gh = tmp / "gh"
    gh.write_text(
        '#!/usr/bin/env bash\n[ -z "$GH_FAILS" ] || exit 1\n'
        'if [[ "$*" == *--paginate* ]]; then echo -n "$OLD_COMMENT"; '
        'else echo "$*" >>"$RUNNER_TEMP/calls"; fi\n'
    )
    tool.chmod(0o755)
    gh.chmod(0o755)

    def run(**env):
        calls = tmp / "calls"
        calls.write_text("")
        base = {"BASE": "main", "PR": "7", "FAIL": "false", "GITHUB_REPOSITORY": "o/r"}
        base |= {"RUNNER_TEMP": str(tmp), "GITHUB_STEP_SUMMARY": str(tmp / "summary")}
        base |= {"PATH": f"{tmp}:{os.environ['PATH']}", "OLD_COMMENT": "", "GH_FAILS": ""}
        out = subprocess.run(
            ["bash", str(SCRIPT)], env={**os.environ, **base, **env}, capture_output=True, text=True
        )
        return out.returncode, out.stdout, calls.read_text()

    return run


@pytest.mark.skipif(shutil.which("bash") is None, reason="the action runs on bash")
def test_action_keeps_one_comment_up_to_date(pr, action):
    assert action() == (0, "", "")  # nothing stale, nothing posted
    assert "-X DELETE repos/o/r/issues/comments/55" in action(OLD_COMMENT="55")[2]

    (pr / "src/01-a.py").write_text("changed\n")
    assert action()[2].startswith("api repos/o/r/issues/7/comments -F body=@")
    assert "-X PATCH repos/o/r/issues/comments/55" in action(OLD_COMMENT="55\n66")[2]
    assert action(FAIL="true")[0] == 1


@pytest.mark.skipif(shutil.which("bash") is None, reason="the action runs on bash")
def test_action_survives_a_read_only_token_but_not_a_broken_check(pr, action):
    (pr / "src/01-a.py").write_text("changed\n")
    code, out, _ = action(GH_FAILS="1")
    assert code == 0
    assert "::warning::" in out

    code, out, calls = action(BASE="nope")
    assert code == 1
    assert "Cannot compare with 'origin/nope'" in out
    assert calls == ""
