import io
import json
import zipfile

from app.export.archive import create_archive, extract_diagram
from app.main import redact_secrets


def test_redacts_sensitive_assignment_values_without_changing_key_names():
    sanitized, was_redacted = redact_secrets(
        "POSTGRES_PASSWORD: super-secret\nAPI_TOKEN=abc123\n"
        "docker login --password hunter2\nPORT=8080\n"
    )

    assert was_redacted is True
    assert "super-secret" not in sanitized
    assert "abc123" not in sanitized
    assert "hunter2" not in sanitized
    assert "PORT=8080" in sanitized
    assert "POSTGRES_PASSWORD: [REDACTED]" in sanitized


def test_archive_contains_markdown_diagram_and_inventory():
    markdown = "# Runbook\n\n```mermaid\nflowchart TD\n  A --> B\n```\n"
    content = create_archive(markdown, [{"filename": "compose.yml", "type": "docker-compose"}])

    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        assert set(archive.namelist()) == {"runbook.md", "diagram.mmd", "inventory.json"}
        assert archive.read("runbook.md").decode() == markdown
        assert archive.read("diagram.mmd").decode() == "flowchart TD\n  A --> B"
        assert json.loads(archive.read("inventory.json"))[0]["filename"] == "compose.yml"
    assert extract_diagram(markdown).startswith("flowchart TD")
