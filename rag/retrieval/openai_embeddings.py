import os
from typing import Any

from openai import OpenAI

from apps.copilot.config import CopilotSettings, _openai_endpoint


class OpenAIEmbeddingClient:
    def __init__(self, client: Any, model: str):
        self.client = client
        self.model = model

    @classmethod
    def from_settings(
        cls,
        settings: CopilotSettings | None = None,
        *,
        model: str | None = None,
    ) -> "OpenAIEmbeddingClient":
        config = settings or CopilotSettings.from_env()
        if not config.openai_api_key:
            raise ValueError("Set OPENAI_API_KEY in the local .env file to create document embeddings.")
        if not config.base_url:
            raise ValueError("Set BASE_URL to your Azure OpenAI-compatible endpoint.")

        base_url, default_query = _openai_endpoint(config.base_url)
        openai_client = OpenAI(
            api_key=config.openai_api_key,
            base_url=base_url,
            default_query=default_query,
            max_retries=1,
            timeout=30,
        )
        return cls(
            openai_client,
            model or os.getenv("RAG_EMBEDDING_MODEL", "text-embedding-3-small"),
        )

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        embeddings: list[list[float] | None] = [None] * len(texts)
        batch_size = 64
        for offset in range(0, len(texts), batch_size):
            batch = texts[offset : offset + batch_size]
            response = self.client.embeddings.create(model=self.model, input=batch)
            for item in response.data:
                embeddings[offset + item.index] = item.embedding
        return [embedding for embedding in embeddings if embedding is not None]

    def embed_query(self, text: str) -> list[float]:
        response = self.client.embeddings.create(model=self.model, input=[text])
        return response.data[0].embedding