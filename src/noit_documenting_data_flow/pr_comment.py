"""The pull request comment that lists diagrams left behind by a code change."""

from __future__ import annotations

from .audit import StalePiece

# Hidden first line, so the GitHub Action can find and update its own comment.
MARKER = "<!-- noit-stale-diagrams -->"
# GitHub refuses comments over 65,536 characters.
MAX_LENGTH = 60_000


def render_comment(stale: list[StalePiece]) -> str:
    """Markdown naming each stale piece, with its current diagram while there is room."""
    comment = (
        f"{MARKER}\n### Diagrams that may need updating\n\n"
        "This branch changes code that these diagrams describe, but not the diagrams.\n"
    )
    for piece in stale:
        verb = "removes" if piece.source_removed else "changes"
        line = f"\nIt {verb} `{piece.source}`; **`{piece.path}`** may need updating.\n"
        diagram = (
            "\n<details><summary>Show the current diagram</summary>\n\n"
            f"```mermaid\n{piece.mermaid}\n```\n\n</details>\n"
        )
        comment += line
        if len(comment) + len(diagram) < MAX_LENGTH:
            comment += diagram
    return comment + "\nIf a diagram is still correct, you can ignore this.\n"
