#!/usr/bin/env python3
"""
MCP Server for NOit Documenting Data Flow.

Provides tools for AI agents to create, update, and manage STAR diagram pieces.
Run with: noit-mcp-server (stdio) or noit-mcp-server --transport http --port 8765
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from mcp.server import Server
from mcp.types import (
    CallToolResult,
    TextContent,
    Tool,
)

from .audit import audit_diagrams
from .config import load_config
from .core import create_piece, list_pieces, load_manifest, safe_piece_path, update_piece
from .generator import build_viewer
from .templates import VIEWER_TEMPLATE

SERVER = Server("noit-documenting-data-flow")


def _get_diagrams_dir() -> Path:
    """Get the diagrams directory from noit.yml (or the default) under cwd."""
    return Path.cwd() / load_config(Path.cwd())["diagrams_dir"]


def _text(text: str) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=text)])


def _error(text: str) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=f"❌ {text}")], isError=True)


@SERVER.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="create_diagram_piece",
            description="Create a new STAR diagram piece from template",
            inputSchema={
                "type": "object",
                "properties": {
                    "slug": {
                        "type": "string",
                        "description": "Slug for the piece (e.g., 'api-handler')",
                    },
                    "title": {"type": "string", "description": "Human-readable title"},
                    "function_path": {
                        "type": "string",
                        "description": "Source file path (e.g., 'src/api/handler.py')",
                    },
                    "issues": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "GitHub issue numbers this diagram is linked to",
                    },
                    "milestone": {"type": "string", "description": "Milestone it belongs to"},
                    "project": {"type": "string", "description": "Project it belongs to"},
                    "group": {
                        "type": "string",
                        "enum": ["infra", "ops", "seq"],
                        "description": "Group for viewer nav",
                        "default": "ops",
                    },
                    "inputs": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "label": {"type": "string"},
                                "description": {"type": "string"},
                            },
                            "required": ["id", "label"],
                        },
                        "description": "Input sources",
                    },
                    "dependencies": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "label": {"type": "string"},
                                "type": {"type": "string", "enum": ["dep", "extSvc"]},
                            },
                            "required": ["id", "label", "type"],
                        },
                        "description": "Dependencies (services, APIs)",
                    },
                    "outputs": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "label": {"type": "string"},
                                "description": {"type": "string"},
                            },
                            "required": ["id", "label"],
                        },
                        "description": "Outputs",
                    },
                },
                "required": ["slug", "title", "function_path"],
            },
        ),
        Tool(
            name="update_diagram_piece",
            description=(
                "Update an existing diagram piece. title/function_path/issues/milestone/project/group "
                "are changed in place. "
                "If any of inputs/dependencies/outputs is given, the diagram is rebuilt from the "
                "given lists, so pass all spokes the piece should keep."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "file": {
                        "type": "string",
                        "description": "Filename (e.g., '01-api-handler.md')",
                    },
                    "title": {"type": "string"},
                    "function_path": {"type": "string"},
                    "issues": {
                        "type": "array",
                        "items": {"type": "integer"},
                        "description": "GitHub issue numbers this diagram is linked to (empty list removes them)",
                    },
                    "milestone": {
                        "type": "string",
                        "description": "Milestone it belongs to (empty removes it)",
                    },
                    "project": {
                        "type": "string",
                        "description": "Project it belongs to (empty removes it)",
                    },
                    "group": {"type": "string", "enum": ["infra", "ops", "seq"]},
                    "inputs": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "label": {"type": "string"},
                                "description": {"type": "string"},
                            },
                            "required": ["id", "label"],
                        },
                    },
                    "dependencies": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "label": {"type": "string"},
                                "type": {"type": "string", "enum": ["dep", "extSvc"]},
                            },
                            "required": ["id", "label", "type"],
                        },
                    },
                    "outputs": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "label": {"type": "string"},
                                "description": {"type": "string"},
                            },
                            "required": ["id", "label"],
                        },
                    },
                },
                "required": ["file"],
            },
        ),
        Tool(
            name="list_diagram_pieces",
            description=(
                "List all diagram pieces as a JSON array of "
                "{file, slug, title, function_path, group, file_path, exists}"
            ),
            inputSchema={"type": "object", "properties": {}},
        ),
        Tool(
            name="get_diagram_piece",
            description="Read a diagram piece's content",
            inputSchema={
                "type": "object",
                "properties": {"file": {"type": "string"}},
                "required": ["file"],
            },
        ),
        Tool(
            name="build_viewer",
            description="Generate the interactive HTML viewer + overview",
            inputSchema={
                "type": "object",
                "properties": {
                    "write": {
                        "type": "boolean",
                        "default": False,
                        "description": "Write the *.generated.* files next to the live ones (default: dry-run to a temp dir)",
                    },
                },
            },
        ),
        Tool(
            name="audit_diagrams",
            description=(
                "Audit diagram pieces for drift against source code. Returns JSON with a "
                "Docs Sync Score (10-100) and findings: missing_source (documented file is "
                "gone), stale (source changed after the piece), unregistered, missing_file, "
                "no_source_ref. Run after code changes; fix stale pieces, then build_viewer."
            ),
            inputSchema={"type": "object", "properties": {}},
        ),
    ]


@SERVER.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> CallToolResult:
    try:
        diagrams_dir = _get_diagrams_dir()
        diagrams_dir.mkdir(parents=True, exist_ok=True)

        if name == "create_diagram_piece":
            return await _create_piece(diagrams_dir, arguments)

        if name == "update_diagram_piece":
            return await _update_piece(diagrams_dir, arguments)

        if name == "list_diagram_pieces":
            return await _list_pieces(diagrams_dir)

        if name == "get_diagram_piece":
            return await _get_piece(diagrams_dir, arguments["file"])

        if name == "build_viewer":
            return await _build_viewer(diagrams_dir, arguments.get("write", False))
    except ValueError as e:
        return _error(str(e))
    except KeyError as e:
        return _error(f"Missing required field {e}")

    if name == "audit_diagrams":
        return await _audit(diagrams_dir)

    return CallToolResult(
        content=[TextContent(type="text", text=f"Unknown tool: {name}")], isError=True
    )


async def _create_piece(diagrams_dir: Path, args: dict) -> CallToolResult:
    group = args.get("group", "ops")
    path = create_piece(
        diagrams_dir,
        args["slug"],
        args["title"],
        args["function_path"],
        group,
        args.get("inputs"),
        args.get("dependencies"),
        args.get("outputs"),
        {k: args[k] for k in ("issues", "milestone", "project") if k in args},
    )
    return _text(
        f"✅ Created {path.name} in group '{group}'\n   Path: {path}\n   Added to manifest and .pages"
    )


async def _update_piece(diagrams_dir: Path, args: dict) -> CallToolResult:
    changed = update_piece(diagrams_dir, args["file"], args)
    return _text(f"✅ Updated {args['file']}: {', '.join(changed)}")


async def _list_pieces(diagrams_dir: Path) -> CallToolResult:
    pieces = list_pieces(diagrams_dir, Path.cwd())
    return _text(json.dumps(pieces, ensure_ascii=False, indent=2))


async def _get_piece(diagrams_dir: Path, filename: str) -> CallToolResult:
    path = safe_piece_path(diagrams_dir, filename)
    if not path.exists():
        return _error(f"File not found: {filename}")

    return _text(path.read_text(encoding="utf-8"))


async def _audit(diagrams_dir: Path) -> CallToolResult:
    manifest = load_manifest(diagrams_dir)
    report = audit_diagrams(manifest, diagrams_dir, Path.cwd())
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(report.to_dict(), indent=2))]
    )


async def _build_viewer(diagrams_dir: Path, write: bool) -> CallToolResult:
    manifest = load_manifest(diagrams_dir)

    if not manifest.get("diagrams"):
        return CallToolResult(
            content=[
                TextContent(type="text", text="❌ No diagrams in manifest. Add pieces first.")
            ],
            isError=True,
        )

    try:
        html_out, overview = build_viewer(manifest, diagrams_dir, VIEWER_TEMPLATE)
    except Exception as e:
        return CallToolResult(
            content=[TextContent(type="text", text=f"❌ Build failed: {e}")], isError=True
        )

    if write:
        config = load_config(Path.cwd())
        out_html = Path.cwd() / config["out_html"]
        out_overview = Path.cwd() / config["out_overview"]
        out_html.parent.mkdir(parents=True, exist_ok=True)
        out_overview.parent.mkdir(parents=True, exist_ok=True)
        out_html.write_text(html_out, encoding="utf-8")
        out_overview.write_text(overview, encoding="utf-8")
        return CallToolResult(
            content=[
                TextContent(
                    type="text",
                    text=(
                        f"✅ Built viewer + overview\n   HTML: {out_html}\n   Overview: {out_overview}\n\n"
                        "Review, then replace the live viewer with: "
                        "noit-diagram-rollup build --write --out-html docs/architecture_diagrams.html"
                    ),
                )
            ]
        )
    else:
        import tempfile

        scratch = Path(tempfile.mkdtemp(prefix="noit_diagram_"))
        out_html = scratch / "architecture_diagrams.generated.html"
        out_overview = scratch / "OVERVIEW.generated.md"
        out_html.write_text(html_out, encoding="utf-8")
        out_overview.write_text(overview, encoding="utf-8")
        return CallToolResult(
            content=[
                TextContent(
                    type="text",
                    text=f"🔍 DRY-RUN: {len(manifest['diagrams'])} pieces\n   HTML: {out_html}\n   Overview: {out_overview}\n\nRe-run with write=true to emit to real paths.",
                )
            ]
        )


TOKEN_ENV = "NOIT_MCP_TOKEN"


def create_http_app(token: str) -> Any:
    """Streamable HTTP app at /mcp that rejects requests without the bearer token."""
    import contextlib
    import hmac

    from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    manager = StreamableHTTPSessionManager(app=SERVER)
    expected = f"Bearer {token}".encode()

    class AuthorizedMcp:
        async def __call__(self, scope, receive, send):
            headers = dict(scope.get("headers") or [])
            if not hmac.compare_digest(headers.get(b"authorization", b""), expected):
                response = JSONResponse({"error": "unauthorized"}, status_code=401)
                await response(scope, receive, send)
                return
            await manager.handle_request(scope, receive, send)

    @contextlib.asynccontextmanager
    async def lifespan(_app):
        async with manager.run():
            yield

    return Starlette(
        routes=[Route("/mcp", endpoint=AuthorizedMcp(), methods=["GET", "POST", "DELETE"])],
        lifespan=lifespan,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="NOit Documenting Data Flow MCP Server")
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()

    if args.transport == "stdio":
        import asyncio

        from mcp.server.stdio import stdio_server as stdio_server_cm

        async def run_stdio():
            async with stdio_server_cm() as (read, write):
                await SERVER.run(read, write, SERVER.create_initialization_options())

        asyncio.run(run_stdio())
    else:
        token = os.environ.get(TOKEN_ENV)
        if not token:
            print(
                f"HTTP transport requires a bearer token: set {TOKEN_ENV} and send "
                f"'Authorization: Bearer <token>' from the client.",
                file=sys.stderr,
            )
            return 2
        import uvicorn

        uvicorn.run(create_http_app(token), host=args.host, port=args.port)

    return 0


if __name__ == "__main__":
    sys.exit(main())
