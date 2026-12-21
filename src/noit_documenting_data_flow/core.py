"""Shared core: create, update and list diagram pieces, and keep the manifest in step.

The CLI and the MCP server are thin wrappers over these functions.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from .generator import parse_piece, split_front_matter, validate_meta

HUB_PATH_RE = re.compile(r'hub\["[^"]*<br/>([^"]*)"\]')
NODE_ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def _label(text: str) -> str:
    """Escape text for a quoted Mermaid label."""
    return str(text).replace('"', "#quot;")


def validate_node(node: dict[str, Any], *, kind: str) -> None:
    """Validate a node dict against the expected diagram schema."""
    if not NODE_ID_RE.match(node["id"]):
        raise ValueError(f"Invalid node id {node['id']!r}: use letters, digits and _ only")
    if kind == "dependency" and node.get("type") not in ("dep", "extSvc"):
        raise ValueError(f"Invalid dependency type {node.get('type')!r}: use 'dep' or 'extSvc'")


def build_mermaid(
    title: str,
    function_path: str,
    inputs: list[dict[str, Any]] | None = None,
    dependencies: list[dict[str, Any]] | None = None,
    outputs: list[dict[str, Any]] | None = None,
) -> str:
    """Build the Mermaid graph for a STAR diagram piece."""
    inputs = inputs or []
    dependencies = dependencies or []
    outputs = outputs or []

    for node in inputs:
        validate_node(node, kind="input")
    for node in dependencies:
        validate_node(node, kind="dependency")
    for node in outputs:
        validate_node(node, kind="output")

    lines = ["graph LR", f'    hub["⚙️ {_label(title)}<br/>{_label(function_path)}"]:::hub']

    if inputs:
        lines.append('    subgraph In["📥 Inputs"]')
        for node in inputs:
            desc = f"<br/>{_label(node.get('description', ''))}" if node.get("description") else ""
            lines.append(f'        {node["id"]}["{_label(node["label"])}{desc}"]:::input')
        lines.append("    end")

    if dependencies:
        lines.append('    subgraph Deps["🤖 Dependencies"]')
        for node in dependencies:
            lines.append(f'        {node["id"]}["{_label(node["label"])}"]:::{node["type"]}')
        lines.append("    end")

    if outputs:
        lines.append('    subgraph Out["💾 Outputs"]')
        for node in outputs:
            desc = f"<br/>{_label(node.get('description', ''))}" if node.get("description") else ""
            lines.append(f'        {node["id"]}["{_label(node["label"])}{desc}"]:::output')
        lines.append("    end")

    for node in inputs:
        lines.append(f"    {node['id']} --> hub")
    for node in dependencies:
        if node["type"] == "extSvc":
            lines.append(f'    hub -->|"query"| {node["id"]}')
        else:
            lines.append(f'    hub <-->|"read/write"| {node["id"]}')
    for node in outputs:
        lines.append(f'    hub ==>|"result"| {node["id"]}')

    lines.extend(
        [
            "",
            "    classDef hub      fill:#4A148C,stroke:#CE93D8,color:#F3E5F9,stroke-width:3px",
            "    classDef input    fill:#37474F,stroke:#78909C,color:#CFD8DC,stroke-width:1px",
            "    classDef dep      fill:#0D47A1,stroke:#42A5F5,color:#BBDEFB,stroke-width:1px",
            "    classDef extSvc   fill:#E65100,stroke:#FFB74D,color:#FFF3E0,stroke-width:2px",
            "    classDef output   fill:#1B5E20,stroke:#66BB6A,color:#C8E6C9,stroke-width:2px",
        ]
    )
    return "\n".join(lines)


def render_front_matter(meta: dict[str, Any]) -> str:
    """Render metadata as a front matter block, leaving out empty values."""
    values = {k: v for k, v in validate_meta(meta).items() if v}
    if not values:
        return ""
    return f"---\n{yaml.safe_dump(values, sort_keys=False, allow_unicode=True)}---\n\n"


def render_piece(title: str, desc: str, mermaid: str, meta: dict[str, Any] | None = None) -> str:
    """Render a standard Markdown piece."""
    return f"""{render_front_matter(meta or {})}# {title}

{desc}

```mermaid
{mermaid}
```

---

*Rendered natively by MkDocs Material (Mermaid). This piece is the source of truth; the interactive
[Architecture Diagrams](../../architecture_diagrams.html) viewer is generated from it by
`noit-diagram-rollup build`.*
"""


def function_path_from_mermaid(mermaid: str) -> str:
    """Extract the source path encoded in the hub label."""
    match = HUB_PATH_RE.search(mermaid)
    return match.group(1) if match else ""


def load_manifest(diagrams_dir: Path) -> dict[str, Any]:
    path = diagrams_dir / "rollup.manifest.yml"
    if not path.exists():
        return {"title": "Architecture Diagrams", "subtitle": "", "groups": [], "diagrams": []}
    manifest: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    manifest["diagrams"] = manifest.get("diagrams") or []
    return manifest


def save_manifest(diagrams_dir: Path, manifest: dict[str, Any]) -> None:
    (diagrams_dir / "rollup.manifest.yml").write_text(
        yaml.dump(manifest, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )


def _add_to_pages(diagrams_dir: Path, filename: str) -> None:
    pages_path = diagrams_dir / ".pages"
    lines = []
    if pages_path.exists():
        lines = [
            line.strip()
            for line in pages_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
    if filename not in lines:
        lines.append(filename)
        pages_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def safe_piece_path(diagrams_dir: Path, filename: str) -> Path:
    """Resolve a piece filename, refusing anything outside the diagrams folder."""
    path = (diagrams_dir / filename).resolve()
    if path.parent != diagrams_dir.resolve() or path.suffix != ".md":
        raise ValueError(f"Not a diagram piece in {diagrams_dir.name}/: {filename}")
    return path


def create_piece(
    diagrams_dir: Path,
    slug: str,
    title: str,
    function_path: str,
    group: str = "ops",
    inputs: list[dict[str, Any]] | None = None,
    dependencies: list[dict[str, Any]] | None = None,
    outputs: list[dict[str, Any]] | None = None,
    meta: dict[str, Any] | None = None,
) -> Path:
    """Write the next numbered piece and register it in the manifest and .pages.

    meta holds the optional issues, milestone and project it is linked to.
    """
    numbers = [int(f.name[:2]) for f in diagrams_dir.glob("[0-9][0-9]-*.md")]
    filename = f"{max(numbers, default=0) + 1:02d}-{slug}.md"
    path = safe_piece_path(diagrams_dir, filename)
    if path.name != filename:
        raise ValueError(f"Invalid slug {slug!r}: use a plain name such as my-api")

    mermaid = build_mermaid(title, function_path, inputs, dependencies, outputs)
    desc = f"STAR diagram for {title} — generated by NOit Documenting Data Flow."
    content = render_piece(title, desc, mermaid, {"source": function_path, **(meta or {})})
    path.write_text(content, encoding="utf-8")

    manifest = load_manifest(diagrams_dir)
    manifest["diagrams"].append({"file": filename, "group": group})
    save_manifest(diagrams_dir, manifest)
    _add_to_pages(diagrams_dir, filename)
    return path


def update_piece(diagrams_dir: Path, filename: str, changes: dict[str, Any]) -> list[str]:
    """Apply changes to a piece and return what changed.

    title, function_path, issues, milestone, project and group are changed in place; an empty
    issues, milestone or project removes it. If any of inputs, dependencies or outputs is
    given, the diagram is rebuilt from the given lists.
    """
    path = safe_piece_path(diagrams_dir, filename)
    if not path.exists():
        raise ValueError(f"File not found: {filename}")

    existing = parse_piece(path)
    hub_path = function_path_from_mermaid(existing["mermaid"])
    title = changes.get("title", existing["title"])
    function_path = changes.get("function_path", hub_path or existing["meta"].get("source", ""))

    mermaid = existing["mermaid"]
    if any(k in changes for k in ("inputs", "dependencies", "outputs")):
        mermaid = build_mermaid(
            title,
            function_path,
            changes.get("inputs"),
            changes.get("dependencies"),
            changes.get("outputs"),
        )
    elif hub_path:
        hub = f'hub["⚙️ {_label(title)}<br/>{_label(function_path)}"]'
        mermaid = HUB_PATH_RE.sub(lambda _: hub, mermaid, count=1)

    text = path.read_text(encoding="utf-8")
    body = split_front_matter(text)[1]
    front = text[: len(text) - len(body)]
    linked: dict[str, Any] = {
        k: changes[k] for k in ("issues", "milestone", "project") if k in changes
    }
    if "function_path" in changes:
        linked["source"] = function_path
    if linked:
        front = render_front_matter({**existing["meta"], **linked})
    body = body.replace(existing["mermaid"], mermaid, 1)
    body = re.sub(r"^# .*$", lambda _: f"# {title}", body, count=1, flags=re.MULTILINE)
    path.write_text(front + body, encoding="utf-8")

    changed = ["content"]
    if "group" in changes:
        manifest = load_manifest(diagrams_dir)
        for entry in manifest["diagrams"]:
            if entry["file"] == path.name:
                entry["group"] = changes["group"]
                break
        else:
            manifest["diagrams"].append({"file": path.name, "group": changes["group"]})
        save_manifest(diagrams_dir, manifest)
        changed.append(f"group '{changes['group']}'")
    return changed


def list_pieces(diagrams_dir: Path, root: Path) -> list[dict[str, Any]]:
    """Describe every piece in the manifest; file_path is relative to root."""
    pieces = []
    for entry in load_manifest(diagrams_dir)["diagrams"]:
        path = diagrams_dir / entry["file"]
        exists = path.exists()
        piece = parse_piece(path) if exists else {"title": entry["file"], "mermaid": "", "meta": {}}
        pieces.append(
            {
                "file": entry["file"],
                "slug": re.sub(r"^\d+-", "", path.stem),
                "title": piece["title"],
                "function_path": piece["meta"].get("source")
                or function_path_from_mermaid(piece["mermaid"]),
                "group": entry["group"],
                "file_path": path.relative_to(root).as_posix(),
                "exists": exists,
            }
        )
    return pieces
