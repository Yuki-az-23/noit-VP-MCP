#!/usr/bin/env python3
"""
CLI for NOit Documenting Data Flow.

Commands:
  init      Initialize diagram structure in current project
  new       Create a numbered piece and register it
  build     Build viewer + overview (dry-run by default)
  validate  Validate all pieces have valid mermaid + required fields
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

import yaml

from . import __version__
from .audit import audit_diagrams, stale_since
from .config import load_config
from .core import create_piece, load_manifest
from .generator import build_viewer, parse_piece
from .pr_comment import render_comment
from .templates import (
    DIAGRAM_TEMPLATE,
    MANIFEST_TEMPLATE,
    MERMAID_INTERACTIVE_CSS,
    MERMAID_INTERACTIVE_JS,
    MERMAID_STYLE,
    MKDOCS_SNIPPET,
    PAGES_TEMPLATE,
    VIEWER_TEMPLATE,
)


def cmd_init(args: argparse.Namespace) -> int:
    """Initialize diagram structure in current project."""
    cwd = Path.cwd()
    diagrams_dir = cwd / load_config(cwd)["diagrams_dir"]
    diagrams_dir.mkdir(parents=True, exist_ok=True)

    # Create directories
    (cwd / "docs" / "architecture").mkdir(parents=True, exist_ok=True)
    (cwd / "docs" / "javascripts").mkdir(parents=True, exist_ok=True)
    (cwd / "docs" / "stylesheets").mkdir(parents=True, exist_ok=True)
    (cwd / "scripts").mkdir(parents=True, exist_ok=True)
    (cwd / ".claude" / "skills" / "documenting-data-flow").mkdir(parents=True, exist_ok=True)

    # Write template files
    files_to_write = [
        (diagrams_dir / "00-template.md", DIAGRAM_TEMPLATE),
        (diagrams_dir / "rollup.manifest.yml", MANIFEST_TEMPLATE),
        (diagrams_dir / ".pages", PAGES_TEMPLATE),
        (diagrams_dir / "mermaid-style.md", MERMAID_STYLE),
        (cwd / "docs" / "javascripts" / "mermaid-interactive.js", MERMAID_INTERACTIVE_JS),
        (cwd / "docs" / "stylesheets" / "mermaid-interactive.css", MERMAID_INTERACTIVE_CSS),
        (cwd / ".claude" / "skills" / "documenting-data-flow" / "SKILL.md", SKILL_TEMPLATE),
    ]

    for path, content in files_to_write:
        if path.exists() and not args.force:
            print(f"  [SKIP]  Skip (exists): {path.relative_to(cwd)}")
        else:
            path.write_text(content, encoding="utf-8")
            print(f"  [OK] Created: {path.relative_to(cwd)}")

    # Show mkdocs snippet
    print("\n[NOTE] Add to your mkdocs.yml:")
    print(MKDOCS_SNIPPET)

    print("\n[OK] Initialized! Next steps:")
    print('  1. Run: noit-diagram-rollup new my-api --title "My API" --source src/api.py')
    print("  2. Edit the piece (STAR pattern: hub = your function), see 00-template.md")
    print("  3. Run: noit-diagram-rollup build --write")
    return 0


def cmd_new(args: argparse.Namespace) -> int:
    """Create a piece and register it in the manifest and .pages."""
    cwd = Path.cwd()
    diagrams_dir = cwd / load_config(cwd)["diagrams_dir"]
    if not (diagrams_dir / "rollup.manifest.yml").exists():
        print(f"[ERROR] Manifest not found: {diagrams_dir / 'rollup.manifest.yml'}")
        print("   Run 'noit-diagram-rollup init' first")
        return 1

    groups = [g["id"] for g in load_manifest(diagrams_dir).get("groups") or []]
    if args.group not in groups:
        raise ValueError(f"Unknown group '{args.group}'; the manifest has: {', '.join(groups)}")

    path = create_piece(diagrams_dir, args.slug, args.title, args.source, args.group)
    print(f"[OK] Created {path} and added it to the manifest and .pages")
    print("   Next: add its inputs, dependencies and outputs (00-template.md shows how)")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    """Build the viewer and overview."""
    cwd = Path.cwd()
    config = load_config(cwd)
    diagrams_dir = cwd / (args.diagrams_dir or config["diagrams_dir"])
    out_html_arg = args.out_html or config["out_html"]
    out_overview_arg = args.out_overview or config["out_overview"]
    manifest_path = Path(args.manifest) if args.manifest else diagrams_dir / "rollup.manifest.yml"

    if not manifest_path.exists():
        print(f"[ERROR] Manifest not found: {manifest_path}")
        print("   Run 'noit-diagram-rollup init' first, or specify --manifest")
        return 1

    template = VIEWER_TEMPLATE
    if args.template and Path(args.template).exists():
        template = Path(args.template).read_text(encoding="utf-8")

    try:
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        print(f"[ERROR] Invalid manifest YAML: {e}")
        return 1

    try:
        html_out, overview = build_viewer(manifest, diagrams_dir, template)
    except (ValueError, FileNotFoundError) as e:
        print(f"[ERROR] Build failed: {e}")
        return 1

    dry = not args.write
    if dry:
        scratch = Path(tempfile.mkdtemp(prefix="noit_diagram_rollup_"))
        out_html = scratch / Path(out_html_arg).name
        out_overview = scratch / Path(out_overview_arg).name
    else:
        out_html = cwd / out_html_arg
        out_overview = cwd / out_overview_arg
        out_html.parent.mkdir(parents=True, exist_ok=True)
        out_overview.parent.mkdir(parents=True, exist_ok=True)

    out_html.write_text(html_out, encoding="utf-8")
    out_overview.write_text(overview, encoding="utf-8")

    n = len(manifest["diagrams"])
    print(f"{'DRY-RUN' if dry else 'WROTE'}: {n} pieces -> viewport + overview")
    print(f"  HTML     : {out_html}")
    print(f"  Overview : {out_overview}")

    if dry:
        live_html = cwd / "docs" / "architecture_diagrams.html"
        if live_html.exists():
            print("\n[DIFF] Diff vs live viewer:")
            print(f"   git --no-pager diff --no-index {live_html} {out_html}")
        print("\n[TIP] Review, then re-run with --write to emit to real paths.")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    """Validate all diagram pieces."""
    cwd = Path.cwd()
    diagrams_dir = cwd / (args.diagrams_dir or load_config(cwd)["diagrams_dir"])
    manifest_path = Path(args.manifest) if args.manifest else diagrams_dir / "rollup.manifest.yml"

    if not manifest_path.exists():
        print(f"❌ Manifest not found: {manifest_path}")
        return 1

    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))

    errors = []
    warnings = []

    for i, entry in enumerate(manifest["diagrams"], 1):
        path = diagrams_dir / entry["file"]
        if not path.exists():
            errors.append(f"  {i}. {entry['file']}: FILE NOT FOUND")
            continue

        try:
            piece = parse_piece(path)
            # Check required fields
            if not piece["title"] or piece["title"] == path.stem:
                warnings.append(f"  {i}. {entry['file']}: Title defaults to filename")
            if not piece["desc"]:
                warnings.append(
                    f"  {i}. {entry['file']}: No description (first paragraph after H1)"
                )
            if "FUNCTION_NAME" in piece["mermaid"]:
                warnings.append(
                    f"  {i}. {entry['file']}: Contains template placeholder FUNCTION_NAME"
                )
            print(f"  [OK] {i}. {entry['file']}: {piece['title']}")
        except ValueError as e:
            errors.append(f"  {i}. {entry['file']}: {e}")
        except Exception as e:
            errors.append(f"  {i}. {entry['file']}: Unexpected error - {e}")

    if warnings:
        print("\n[WARN] Warnings:")
        for w in warnings:
            print(w)

    if errors:
        print("\n[ERRORS]:")
        for err in errors:
            print(err)
        return 1

    print(f"\n[OK] All {len(manifest['diagrams'])} pieces valid!")
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    """Audit pieces for drift against the source code they document."""
    cwd = Path.cwd()
    diagrams_dir = cwd / (args.diagrams_dir or load_config(cwd)["diagrams_dir"])
    manifest_path = Path(args.manifest) if args.manifest else diagrams_dir / "rollup.manifest.yml"

    if not manifest_path.exists():
        print(f"[ERROR] Manifest not found: {manifest_path}")
        print("   Run 'noit-diagram-rollup init' first, or specify --manifest")
        return 1

    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    report = audit_diagrams(manifest, diagrams_dir, cwd, args.base)

    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        if report.score >= 80:
            band = "IN SYNC"
        elif report.score >= 50:
            band = "DRIFTING"
        else:
            band = "OUT OF SYNC"
        print(f"Docs Sync Score: {report.score}/100  [{band}]")
        print(f"Pieces audited: {report.total_pieces}")
        if report.findings:
            print("\n[FINDINGS]")
            for f in report.findings:
                print(f"  [{f.kind.upper()}] {f.piece}: {f.detail}")
        else:
            print("\n[OK] No drift detected - diagrams match the code.")

    if args.fail_under and report.score < args.fail_under:
        print(f"\n[FAIL] Score {report.score} below --fail-under {args.fail_under}")
        return 1
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    """Print a pull request comment naming the diagrams a branch left behind."""
    cwd = Path.cwd()
    diagrams_dir = cwd / load_config(cwd)["diagrams_dir"]
    if not (diagrams_dir / "rollup.manifest.yml").exists():
        print(f"[ERROR] Manifest not found: {diagrams_dir / 'rollup.manifest.yml'}")
        print("   Run 'noit-diagram-rollup init' first")
        return 1

    stale = stale_since(args.base, load_manifest(diagrams_dir), diagrams_dir, cwd)
    print(render_comment(stale) if stale else "[OK] No diagram was left behind.")
    return 1 if stale and args.fail else 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="noit-diagram-rollup",
        description="NOit Documenting Data Flow - STAR diagrams -> interactive viewer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", help="Initialize diagram structure in current project")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing files")
    p_init.set_defaults(func=cmd_init)

    # new
    p_new = sub.add_parser("new", help="Create a numbered piece and register it")
    p_new.add_argument("slug", help="Short file name, e.g. my-api")
    p_new.add_argument("--title", required=True, help="Human-readable title")
    p_new.add_argument("--source", required=True, help="Source file it documents, e.g. src/api.py")
    p_new.add_argument("--group", default="ops", help="Group id from the manifest (default: ops)")
    p_new.set_defaults(func=cmd_new)

    # build
    p_build = sub.add_parser("build", help="Build viewer + overview")
    p_build.add_argument(
        "--diagrams-dir",
        help="Diagrams folder (default: from noit.yml, else docs/architecture/diagrams)",
    )
    p_build.add_argument(
        "--manifest", help="Manifest file (default: <diagrams-dir>/rollup.manifest.yml)"
    )
    p_build.add_argument("--template", help="Viewer template HTML")
    p_build.add_argument(
        "--out-html",
        help="Output HTML path (default: from noit.yml, else docs/architecture_diagrams.generated.html)",
    )
    p_build.add_argument(
        "--out-overview",
        help="Output overview path (default: from noit.yml, else <diagrams-dir>/OVERVIEW.generated.md)",
    )
    p_build.add_argument(
        "--write", action="store_true", help="Write to real paths (default: dry-run)"
    )
    p_build.set_defaults(func=cmd_build)

    # validate
    p_val = sub.add_parser("validate", help="Validate all diagram pieces")
    p_val.add_argument(
        "--diagrams-dir",
        help="Diagrams folder (default: from noit.yml, else docs/architecture/diagrams)",
    )
    p_val.add_argument("--manifest", help="Manifest file")
    p_val.set_defaults(func=cmd_validate)

    # audit
    p_audit = sub.add_parser(
        "audit", help="Audit pieces for drift vs source code (Docs Sync Score)"
    )
    p_audit.add_argument(
        "--diagrams-dir",
        help="Diagrams folder (default: from noit.yml, else docs/architecture/diagrams)",
    )
    p_audit.add_argument("--manifest", help="Manifest file")
    p_audit.add_argument(
        "--base", help="Also report pieces left untouched while their source changed since this ref"
    )
    p_audit.add_argument("--json", action="store_true", help="Emit machine-readable JSON report")
    p_audit.add_argument(
        "--fail-under",
        type=int,
        default=0,
        help="Exit 1 if score is below this value (CI gate; 0 = report-only)",
    )
    p_audit.set_defaults(func=cmd_audit)

    # check
    p_check = sub.add_parser(
        "check", help="List diagrams whose source changed on this branch while they did not"
    )
    p_check.add_argument("--base", required=True, help="Branch to compare with, e.g. origin/main")
    p_check.add_argument("--fail", action="store_true", help="Exit 1 if any diagram is listed")
    p_check.set_defaults(func=cmd_check)

    args = parser.parse_args()
    try:
        return int(args.func(args))
    except ValueError as e:
        print(f"[ERROR] {e}")
        return 1


# Skill template for .claude/skills/
SKILL_TEMPLATE = """---
name: documenting-data-flow
description: Use when documenting a function or operation's data flow, adding or updating an architecture diagram, or keeping the interactive diagram viewer and overview in sync in this repo
---

# Documenting Data Flow

## Overview

Architecture is documented as **per-function diagram pieces** under `docs/architecture/diagrams/`.
Each piece is the **source of truth** for one function's data flow. The interactive viewer
(`docs/architecture_diagrams.html`) and the overview index are **generated** from the pieces by
`noit-diagram-rollup build` — you never hand-edit them.

**Inverted source-of-truth:** author the `.md` piece -> run the generator -> the "VP rollup" (HTML
viewport + overview) rebuilds. Do NOT copy Mermaid into the HTML by hand or maintain it twice.

**House convention (every plan + doc, not just architecture):** author diagrams in the STAR
hub-and-spoke layout ([00-template.md](00-template.md)) with the dark palette
([mermaid-style.md](mermaid-style.md)). Every ```` ```mermaid ```` block on the MkDocs site renders
**interactive automatically** — dark pan/zoom/fullscreen viewport, same look as
`architecture_diagrams.html` — via `docs/javascripts/mermaid-interactive.js` +
`docs/stylesheets/mermaid-interactive.css` (wired in `mkdocs.yml`). So just write a `mermaid` fence
anywhere; the viewer treatment is free. No per-page setup.

## Artifact map

| Artifact | Role | You edit it? |
|---|---|---|
| `docs/architecture/diagrams/NN-*.md` | One STAR piece per function — **source** | [OK] yes |
| `docs/architecture/diagrams/rollup.manifest.yml` | nav groups + badge per piece | [OK] yes (add a line) |
| `docs/architecture/diagrams/.pages` | MkDocs nav order (awesome-pages) | [OK] yes (add a line) |
| `docs/architecture_diagrams.html` | interactive pan/zoom viewer | ❌ generated |
| overview index | high-level rollup linking pieces | ❌ generated |

## Authoring a piece (4 steps)

1. **One function = one hub.** Use the STAR hub-and-spoke layout in
   [00-template.md](00-template.md): the function is the center; inputs / dependencies / outputs
   radiate out. Copy it to `NN-your-function.md` and replace the placeholders.
2. **Style it** per [mermaid-style.md](mermaid-style.md): dark `classDef` palette with explicit
   `color:`, `<br/>` (never `\\n`) for line breaks, the shared edge vocabulary (`-->` `==>` `-.->`).
3. **Register nav:** pieces made with `noit-diagram-rollup new <slug> --title ... --source ...` are
   registered for you. For a piece you add by hand, list it in `.pages` and `rollup.manifest.yml`.
4. **Roll up:** run the generator (below), preview with `mkdocs serve`, validate with
   `mkdocs build --strict`.

## Roll up the VP (viewport + overview)

Three deliberate tiers (the MCP `build_viewer` tool follows tiers 1 and 2) — the `--write` default is a **safe `.generated.` sibling**, so replacing the
live viewer is always an explicit choice:

```bash
# 1. dry-run (default): writes to a scratch temp dir + prints a diff hint. Nothing in the repo moves.
noit-diagram-rollup build

# 2. write the *.generated.* siblings
noit-diagram-rollup build --write

# 3. REPLACE the live viewer (only after reviewing tier 1/2): explicit --out-html at the live file.
noit-diagram-rollup build --write --out-html docs/architecture_diagrams.html
```

The generator derives every HTML id from the filename, builds the nav + `diagramIds` for you,
HTML-escapes the Mermaid (so `<br/>` survives), and preserves the pan/zoom shell.

## The documentation loop

After changing any function that has a STAR piece (or adding a new public function):

1. Run `noit-diagram-rollup audit` (or the `audit_diagrams` MCP tool).
2. For every `stale` finding: re-read the source, update the piece's mermaid, re-run audit.
3. For every `missing_source` finding: the code moved or was deleted — fix the hub path or
   remove the piece (and its `.pages` / manifest lines).
4. For every `unregistered` finding: add the piece to `.pages` and `rollup.manifest.yml`.
5. Re-roll the viewer: `noit-diagram-rollup build --write`.

Do not declare a documentation task done while the Docs Sync Score is below 80.

## Common mistakes

- ❌ Hand-editing `architecture_diagrams.html` — the generator owns all of it. Edit the piece, re-run.
- ❌ Treating the HTML as the source — it's generated; the `.md` piece is the source.
- ❌ A flat `graph LR` with generic Inputs->Op->Outputs — use the STAR hub layout.
- ❌ `\\n` in labels — use `<br/>`.
- ❌ Forgetting the `.pages` / manifest entry — the piece won't appear in nav or the rollup.
"""


if __name__ == "__main__":
    sys.exit(main())
