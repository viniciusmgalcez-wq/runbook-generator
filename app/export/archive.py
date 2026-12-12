import io
import json
import re
import zipfile
from typing import Any


def extract_diagram(markdown: str) -> str:
    match = re.search(r"```mermaid\s*\n(.*?)```", markdown, re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else "flowchart TD\n  A[Runbook] --> B[See generated Markdown]"


def create_archive(markdown: str, inventory: list[dict[str, Any]]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("runbook.md", markdown)
        archive.writestr("diagram.mmd", extract_diagram(markdown))
        archive.writestr(
            "inventory.json",
            json.dumps(inventory, ensure_ascii=False, indent=2),
        )
    return buffer.getvalue()
