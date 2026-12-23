# NOit Documenting Data Flow

> **STAR diagram pieces → interactive viewer + overview**  
> By [NOit](https://noit2.com) — Architecture documentation that stays in sync.

[![PyPI](https://img.shields.io/pypi/v/noit-documenting-data-flow)](https://pypi.org/project/noit-documenting-data-flow/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)

## What It Does

```
┌─────────────────────────────────────────────────────────────────┐
│  YOU WRITE THIS (once per function)                            │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ docs/architecture/diagrams/01-api-gateway.md              │   │
│  │ ```mermaid                                                │   │
│  │ graph LR                                                  │   │
│  │   hub["⚙️ handle_request()"]:::hub                        │   │
│  │   in1["📥 HTTP Request"]:::input                          │   │
│  │   dep1["🤖 Auth Service"]:::dep                           │   │
│  │   out1["💾 Response + Logs"]:::output                     │   │
│  │   in1 --> hub --> dep1 ==> out1                           │   │
│  │ ```                                                       │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  GENERATOR CREATES THIS (automatically)                        │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ docs/architecture_diagrams.html  ← Interactive viewer    │   │
│  │ docs/architecture/OVERVIEW.md      ← High-level index    │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

**Source of truth = Markdown pieces. Never hand-edit the HTML.**

**See it on real code:** this project documents itself in
[`docs/architecture/diagrams`](docs/architecture/diagrams).

## Features

| Feature | Description |
|---------|-------------|
| 🎯 **STAR Pattern** | Hub-and-spoke: function = center, inputs/deps/outputs = spokes |
| 🌙 **Dark Theme** | Consistent palette across MkDocs + generated viewer |
| 🔍 **Interactive** | Pan, zoom, fullscreen, fit-to-screen on every diagram |
| 📱 **Responsive** | Works on mobile, tablets, desktop |
| 🏷️ **Grouped Nav** | Filter by Infra / Ops / Sequences (configurable) |
| 🤖 **MCP Server** | AI agents can create/update diagrams via tools |
| 💻 **VS Code Extension** | Sidebar tree to browse and toggle active pieces for the current chat |
| 📦 **Zero Config** | Drop into any MkDocs Material project |
| 🎨 **Every Mermaid Interactive** | All `mermaid` fences get pan/zoom automatically |

## Quick Start

```bash
# Install
pip install noit-documenting-data-flow

# Or with MkDocs for full docs stack
pip install "noit-documenting-data-flow[docs]"

# Initialize in your project
noit-diagram-rollup init

# Add your first diagram piece
noit-diagram-rollup new my-api --title "My API" --source src/api.py
# Creates 01-my-api.md and registers it. Now fill in its inputs, dependencies and outputs
# (00-template.md shows a complete example)

# Preview (dry-run to a temp dir), then write the live viewer
noit-diagram-rollup build
noit-diagram-rollup build --write --out-html docs/architecture_diagrams.html

# Serve docs
mkdocs serve
# Open http://127.0.0.1:8000/architecture_diagrams.html
```

## MCP Server (for AI Agents)

Run the MCP server to let AI agents manage your diagrams:

```bash
# Stdio transport (for Claude Code, etc.)
noit-mcp-server

# Or HTTP transport (streamable HTTP at /mcp; requires a bearer token)
export NOIT_MCP_TOKEN="$(openssl rand -hex 32)"
noit-mcp-server --transport http --port 8765
```

HTTP clients must send a bearer token in the `Authorization` header; without
`NOIT_MCP_TOKEN` set, the server refuses to start.

**Available Tools:**
| Tool | Description |
|------|-------------|
| `create_diagram_piece` | Create a new STAR diagram piece from template |
| `update_diagram_piece` | Update an existing piece |
| `list_diagram_pieces` | List all pieces with metadata |
| `build_viewer` | Generate the interactive HTML viewer |
| `get_diagram_piece` | Read a piece's content |
| `audit_diagrams` | Drift check vs source code — findings + Docs Sync Score (JSON) |

## Keep Docs in Sync — Audit & Docs Sync Score

Inspired by [loop engineering](https://github.com/cobusgreyling/loop-engineering): docs stay
alive only if a loop keeps checking them. `audit` measures drift between your diagram pieces
and the code they document, and reports a **Docs Sync Score** (10–100):

```bash
noit-diagram-rollup audit

Docs Sync Score: 85/100  [IN SYNC]
Pieces audited: 6

[FINDINGS]
  [STALE] 03-generator.md: src/generator.py changed after this piece was last updated
```

| Check | Finding | Meaning |
|-------|---------|---------|
| Source exists | `missing_source` | Hub references a file that is gone |
| Freshness | `stale` | Source committed after the piece was last touched |
| Pull request | `stale_pr` | With `--base`: source changed in this branch, the piece did not |
| Registration | `unregistered` | Piece on disk but missing from the manifest |
| Manifest integrity | `missing_file` | Manifest lists a piece that doesn't exist |
| Source named | `no_source_ref` | Neither the front matter nor the hub label names a source file |

**Score bands:** 80+ in sync · 50–79 drifting · <50 out of sync.
Freshness uses git commit times (mtime fallback outside a repo). The hub label's second line
(`hub["⚙️ name<br/>src/path.py"]`) is what ties a piece to its source — keep it accurate.

### Link a piece to its source, issues and milestone

A piece can start with a front matter block. Every line is optional:

```yaml
---
source: src/api/handler.py
issues: [12, 15]
milestone: v2.0
project: Platform
---
```

The viewer shows the issues and milestone as badges. When `source` is set, `audit` uses it instead
of the hub label. Agents set the same fields through `create_diagram_piece` and
`update_diagram_piece`.

### Rollout, loop-engineering style

1. **L1 — report:** run `noit-diagram-rollup audit` locally; `--json` for scripts.
2. **L2 — gate:** enforce in CI once the score stabilizes:

   ```yaml
   # .github/workflows/docs-sync.yml (step)
   - run: pip install noit-documenting-data-flow
   - run: noit-diagram-rollup audit --fail-under 80
   ```

   On pull requests, add `--base origin/main` to catch code that changed without its diagram. It
   needs the branch history, so check out with `fetch-depth: 0`.

   Or let pull requests say so themselves. This posts one comment naming each diagram whose source
   changed while it did not, updates it on every push, and removes it once the diagrams catch up:

   ```yaml
   # .github/workflows/stale-diagrams.yml
   name: Stale diagrams
   on: pull_request
   permissions:
     contents: read
     pull-requests: write
   jobs:
     check:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v4
           with:
             fetch-depth: 0
         - uses: Yuki-az-23/noit-VP-MCP@main
           with:
             fail: false # true also fails the check
   ```

   Pull requests from forks get a read-only token, so there the list appears in the job summary
   instead of a comment. Run `noit-diagram-rollup check --base origin/main` to see it locally.

3. **L3 — agent loop:** agents call the `audit_diagrams` MCP tool post-merge, update stale
   pieces, and rebuild the viewer — the docs never rot.

## VS Code Extension

A companion extension lives in [`vscode-extension/`](./vscode-extension/) and gives the editor a sidebar tree of all your STAR pieces, grouped by `infra` / `ops` / `seq`. Each piece has a checkbox; toggling it writes the path to `.claude/diagrams-active.md`, a hand-editable Markdown sidecar. A single command — **NOit: Inject Active Diagrams into Chat** — pastes `@path` lines for the active set into the prompt, so the agent sees exactly the pieces you marked.

The sidecar is the source of truth, not the tree: the agent can `@`-reference `.claude/diagrams-active.md` directly even if the extension isn't running. See [`vscode-extension/README.md`](./vscode-extension/README.md) for setup, configuration, and the file layout.

## Project Structure (after `init`)

```
your-project/
├── mkdocs.yml                    # Add: extra_javascript/css for interactive mermaid
├── docs/
│   ├── architecture_diagrams.html    # GENERATED - interactive viewer
│   ├── architecture/
│   │   ├── diagrams/
│   │   │   ├── .pages                    # Nav order (awesome-pages)
│   │   │   ├── rollup.manifest.yml       # Groups + badges
│   │   │   ├── 00-template.md            # STAR template (copy this)
│   │   │   ├── 01-your-function.md       # Your pieces go here
│   │   │   └── mermaid-style.md          # Dark palette reference
│   │   └── OVERVIEW.md                   # GENERATED - high-level index
│   ├── javascripts/
│   │   └── mermaid-interactive.js        # Makes ALL mermaid fences interactive
│   └── stylesheets/
│       └── mermaid-interactive.css       # Dark theme for interactive diagrams
├── vscode-extension/                     # Optional: sidebar tree for active pieces
└── .claude/
    ├── diagrams-active.md                # Active set (managed by extension, hand-editable)
    └── skills/
        └── documenting-data-flow/
            └── SKILL.md                  # Skill definition for agents
```

## Configuration (`noit.yml`)

Optional, at the project root. Every key is optional and defaults to the paths shown:

```yaml
diagrams_dir: docs/architecture/diagrams
out_html: docs/architecture_diagrams.generated.html
out_overview: docs/architecture/diagrams/OVERVIEW.generated.md
```

The CLI and the MCP server (and so the VS Code extension) all read it; CLI flags still win.

## STAR Diagram Template

```mermaid
graph LR
    %% ── STAR hub: the ONE function this piece documents ──
    hub["⚙️ FUNCTION_NAME<br/>src/path/to/module.py"]:::hub

    %% ── Spoke: inputs (data the function reads) ──
    subgraph In["📥 Inputs"]
        in1["INPUT_SOURCE_1<br/>where it comes from"]:::input
        in2["INPUT_SOURCE_2"]:::input
    end

    %% ── Spoke: dependencies (services / models it calls) ──
    subgraph Deps["🤖 Dependencies"]
        dep1["LLM / API / Cache"]:::dep
        svc1["EXTERNAL_SERVICE"]:::extSvc
    end

    %% ── Spoke: outputs (data it writes / emits) ──
    subgraph Out["💾 Outputs"]
        out1["OUTPUT_SINK<br/>store / snapshot / preview"]:::output
    end

    %% ── Streaming edges: in → hub → out ──
    in1 -->|"what flows"| hub
    in2 --> hub
    hub <-->|"read / write"| dep1
    hub -->|"query"| svc1
    hub ==>|"result"| out1

    classDef hub      fill:#4A148C,stroke:#CE93D8,color:#F3E5F9,stroke-width:3px
    classDef input    fill:#37474F,stroke:#78909C,color:#CFD8DC,stroke-width:1px
    classDef dep      fill:#0D47A1,stroke:#42A5F5,color:#BBDEFB,stroke-width:1px
    classDef extSvc   fill:#E65100,stroke:#FFB74D,color:#FFF3E0,stroke-width:2px
    classDef output   fill:#1B5E20,stroke:#66BB6A,color:#C8E6C9,stroke-width:2px
```

**Rules:**
- One function = one hub = one piece (`.md` file)
- Use `<br/>` for line breaks (never `\n`)
- Use edge vocab: `-->` direct, `==>` pipeline, `-.->` async/optional, `<-->` bidirectional
- Register in `.pages` (nav order) and `rollup.manifest.yml` (group + badge)

## MkDocs Integration

Add to your `mkdocs.yml`:

```yaml
extra_javascript:
  - javascripts/mermaid-interactive.js
extra_css:
  - stylesheets/mermaid-interactive.css

plugins:
  - awesome-pages          # enables .pages nav
  - roamlinks              # enables [[wikilinks]]

markdown_extensions:
  - pymdownx.superfences:
      custom_fences:
        - name: mermaid
          class: mermaid
          format: !!python/name:pymdownx.superfences.fence_code_format
```

## CLI Reference

```bash
noit-diagram-rollup --help

Commands:
  init              Initialize diagram structure in current project
  new               Create a numbered piece and register it (--title, --source, --group)
  build             Build viewer + overview (dry-run by default)
  validate          Validate all pieces have valid mermaid + required fields
  audit             Audit pieces for drift vs source code (Docs Sync Score)
  check             List diagrams a branch left behind (--base origin/main, --fail)

Options:
  --diagrams-dir PATH     Diagrams folder (default: docs/architecture/diagrams)
  --manifest PATH         Manifest file (default: <diagrams-dir>/rollup.manifest.yml)
  --out-html PATH         Output HTML (default: docs/architecture_diagrams.generated.html)
  --out-overview PATH     Output overview (default: docs/architecture/diagrams/OVERVIEW.generated.md)
  --write                 Write to real paths (default: dry-run to temp dir)
  --template PATH         Viewer template (default: built-in dark template)
```

## MCP Tools Reference

```json
{
  "create_diagram_piece": {
    "slug": "my-api-handler",
    "title": "API Request Handler",
    "function_path": "src/api/handler.py",
    "group": "ops",
    "inputs": [{"id": "req", "label": "HTTP Request", "description": "JSON + headers"}],
    "dependencies": [{"id": "auth", "label": "Auth Service", "type": "extSvc"}],
    "outputs": [{"id": "resp", "label": "HTTP Response", "description": "JSON + status"}]
  }
}
```

## Manifest Groups

Use these conventional group IDs in `rollup.manifest.yml`:

- `infra` (badge: `infra`)
- `ops` (badge: `ops`)
- `seq` (badge: `seq`)

## Contributing

```bash
git clone https://github.com/Yuki-az-23/noit-VP-MCP
cd noit-VP-MCP
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy src && pytest
```

See [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) and [docs/SECURITY.md](docs/SECURITY.md).

## License

MIT — © 2024 [NOit](https://noit2.com)

---

**Built by NOit** — Making architecture documentation effortless since 2024.  
🌐 [noit2.com](https://noit2.com) | 📧 az@zagent.live
