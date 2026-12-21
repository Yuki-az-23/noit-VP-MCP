import asyncio
import json

import pytest
import yaml
from conftest import make_manifest, make_piece
from starlette.testclient import TestClient

from noit_documenting_data_flow import cli, mcp_server
from noit_documenting_data_flow.generator import parse_piece


def call(name, **arguments):
    result = asyncio.run(mcp_server.call_tool(name, arguments))
    return result.isError, result.content[0].text


API_PIECE = {
    "slug": "api",
    "title": 'Handle "request"',
    "function_path": "src/api.py",
    "group": "infra",
    "inputs": [{"id": "in1", "label": "HTTP"}],
    "dependencies": [{"id": "auth", "label": "Auth", "type": "extSvc"}],
    "outputs": [{"id": "out1", "label": "Response"}],
}


def test_create_writes_piece_manifest_and_pages(diagrams_dir):
    is_error, _ = call("create_diagram_piece", **API_PIECE)
    assert not is_error

    text = (diagrams_dir / "01-api.md").read_text()
    assert 'hub["⚙️ Handle #quot;request#quot;<br/>src/api.py"]:::hub' in text
    assert 'hub -->|"query"| auth' in text
    manifest = yaml.safe_load((diagrams_dir / "rollup.manifest.yml").read_text())
    assert {"file": "01-api.md", "group": "infra"} in manifest["diagrams"]
    assert "01-api.md" in (diagrams_dir / ".pages").read_text()


def test_create_rejects_bad_node_ids(diagrams_dir):
    is_error, text = call(
        "create_diagram_piece",
        slug="x",
        title="X",
        function_path="x.py",
        inputs=[{"id": "a b", "label": "x"}],
    )
    assert is_error
    assert "Invalid node id" in text


def test_list_returns_json_the_extension_reads(diagrams_dir):
    call("create_diagram_piece", **API_PIECE)
    is_error, text = call("list_diagram_pieces")
    assert not is_error
    pieces = {p["file"]: p for p in json.loads(text)}
    assert pieces["01-api.md"] == {
        "file": "01-api.md",
        "slug": "api",
        "title": 'Handle "request"',
        "function_path": "src/api.py",
        "group": "infra",
        "file_path": "docs/architecture/diagrams/01-api.md",
        "exists": True,
    }


def test_update_metadata_keeps_the_spokes(diagrams_dir):
    call("create_diagram_piece", **API_PIECE)
    is_error, _ = call(
        "update_diagram_piece",
        file="01-api.md",
        title="Handle API",
        function_path="src/api/handler.py",
        group="ops",
    )
    assert not is_error

    text = (diagrams_dir / "01-api.md").read_text()
    assert text.startswith("---\nsource: src/api/handler.py\n---\n\n# Handle API\n")
    assert 'hub["⚙️ Handle API<br/>src/api/handler.py"]:::hub' in text
    assert 'hub -->|"query"| auth' in text
    manifest = yaml.safe_load((diagrams_dir / "rollup.manifest.yml").read_text())
    assert {"file": "01-api.md", "group": "ops"} in manifest["diagrams"]


def test_update_with_spokes_rebuilds_the_diagram(diagrams_dir):
    call("create_diagram_piece", **API_PIECE)
    call("update_diagram_piece", file="01-api.md", outputs=[{"id": "logs", "label": "Logs"}])

    text = (diagrams_dir / "01-api.md").read_text()
    assert 'hub ==>|"result"| logs' in text
    assert "auth" not in text


@pytest.mark.parametrize("tool", ["get_diagram_piece", "update_diagram_piece"])
@pytest.mark.parametrize("name", ["../../../.env", "/etc/passwd", "rollup.manifest.yml"])
def test_files_outside_the_diagrams_folder_are_refused(project, tool, name):
    (project / ".env").write_text("SECRET=1")
    is_error, text = call(tool, file=name)
    assert is_error
    assert "SECRET" not in text


def test_build_viewer_write_matches_the_cli(project):
    is_error, _ = call("build_viewer", write=True)
    assert not is_error
    assert (project / "docs/architecture_diagrams.generated.html").is_file()
    assert not (project / "docs/architecture_diagrams.html").exists()


def test_http_app_requires_the_bearer_token():
    app = mcp_server.create_http_app("s3cret")
    with TestClient(app) as client:
        assert client.post("/mcp", json={}).status_code == 401
        bad = client.post("/mcp", json={}, headers={"Authorization": "Bearer nope"})
        assert bad.status_code == 401


def test_http_mode_refuses_to_start_without_a_token(monkeypatch):
    monkeypatch.delenv(mcp_server.TOKEN_ENV, raising=False)
    monkeypatch.setattr("sys.argv", ["noit-mcp-server", "--transport", "http"])
    assert mcp_server.main() == 2


def test_create_tool_and_new_command_write_the_same_piece(project, monkeypatch):
    diagrams = project / "docs/architecture/diagrams"
    call("create_diagram_piece", slug="api", title="API", function_path="src/api.py")
    argv = ["noit-diagram-rollup", "new", "api", "--title", "API", "--source", "src/api.py"]
    monkeypatch.setattr("sys.argv", argv)
    assert cli.main() == 0
    assert (diagrams / "01-api.md").read_text() == (diagrams / "02-api.md").read_text()


def test_links_are_saved_shown_and_removable(diagrams_dir):
    make_piece(diagrams_dir, "01-old.md", "src/a.py")  # a piece without front matter
    make_manifest(diagrams_dir, ["01-old.md"])
    assert not call("update_diagram_piece", file="01-old.md", issues=[12, 15], milestone="v2")[0]

    path = diagrams_dir / "01-old.md"
    assert parse_piece(path)["meta"] == {"issues": [12, 15], "milestone": "v2"}
    assert not call("update_diagram_piece", file="01-old.md", issues=[], milestone="")[0]
    assert path.read_text().startswith("# Handler\n")


def test_update_leaves_unrelated_front_matter_alone(diagrams_dir):
    path = make_piece(diagrams_dir, "01-a.md", "src/a.py")
    front = "---\n# owner: platform team\nhide: [toc]\nissues: [3]\n---\n\n"
    path.write_text(front + path.read_text())

    assert not call("update_diagram_piece", file="01-a.md", title="New")[0]
    assert path.read_text().startswith(front + "# New\n")
    assert not call("update_diagram_piece", file="01-a.md", project="Core")[0]
    assert parse_piece(path)["meta"] == {"hide": ["toc"], "issues": [3], "project": "Core"}
