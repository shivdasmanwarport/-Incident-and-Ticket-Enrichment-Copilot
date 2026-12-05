from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RagDocument:
    document_id: str
    title: str
    text: str
    source_path: str
    metadata: dict[str, Any]


@dataclass(frozen=True)
class RagChunk:
    document_id: str
    title: str
    text: str
    source_path: str
    chunk_index: int
    metadata: dict[str, Any]

    @property
    def citation(self) -> str:
        return f"[{self.document_id}#chunk-{self.chunk_index}]"