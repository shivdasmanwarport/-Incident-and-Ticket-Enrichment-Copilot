from pathlib import Path
from typing import Any

import yaml

from rag.models import RagDocument


class DocumentIngestionError(ValueError):
    pass


def load_markdown_documents(directory: str | Path) -> list[RagDocument]:
    root = Path(directory)
    if not root.is_dir():
        raise DocumentIngestionError(f"Document directory does not exist: {root}")

    documents = []
    for path in sorted(root.rglob("*.md")):
        metadata, text = _parse_document(path)
        documents.append(
            RagDocument(
                document_id=str(metadata["id"]),
                title=str(metadata["title"]),
                text=text,
                source_path=path.as_posix(),
                metadata={key: value for key, value in metadata.items() if key not in {"id", "title"}},
            )
        )
    return documents


def _parse_document(path: Path) -> tuple[dict[str, Any], str]:
    content = path.read_text(encoding="utf-8")
    if not content.startswith("---\n"):
        raise DocumentIngestionError(f"Document is missing YAML front matter: {path.name}")
    try:
        _, front_matter, text = content.split("---", 2)
        metadata = yaml.safe_load(front_matter)
    except (ValueError, yaml.YAMLError) as exc:
        raise DocumentIngestionError(f"Invalid YAML front matter in {path.name}.") from exc

    if not isinstance(metadata, dict) or not metadata.get("id") or not metadata.get("title"):
        raise DocumentIngestionError(f"Document metadata requires 'id' and 'title': {path.name}")
    if not text.strip():
        raise DocumentIngestionError(f"Document has no body text: {path.name}")
    return metadata, text.strip()