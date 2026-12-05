import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    alarm_api_base_url: str = "http://127.0.0.1:8000"
    alarm_api_token: str = "demo-token"
    timeout_seconds: float = 5.0
    max_retries: int = 2
    client_id: str = "incident-enrichment-mcp"
    metadata_tag: str = "mcp-tool"

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)
        timeout_seconds = float(os.getenv("ALARM_API_TIMEOUT_SECONDS", "5"))
        max_retries = int(os.getenv("ALARM_API_MAX_RETRIES", "2"))
        if timeout_seconds <= 0:
            raise ValueError("ALARM_API_TIMEOUT_SECONDS must be greater than zero.")
        if max_retries < 0:
            raise ValueError("ALARM_API_MAX_RETRIES cannot be negative.")

        return cls(
            alarm_api_base_url=os.getenv("ALARM_API_BASE_URL", "http://127.0.0.1:8000").rstrip("/"),
            alarm_api_token=os.getenv("ALARM_API_TOKEN", "demo-token"),
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            client_id=os.getenv("MCP_CLIENT_ID", "incident-enrichment-mcp"),
            metadata_tag=os.getenv("MCP_METADATA_TAG", "mcp-tool"),
        )