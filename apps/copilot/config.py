import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit, urlunsplit

from dotenv import load_dotenv


def _openai_endpoint(base_url: str) -> tuple[str, dict[str, str]]:
    parts = urlsplit(base_url)
    path = parts.path.rstrip("/")
    query = {key: values[-1] for key, values in parse_qs(parts.query).items()}
    if "/api/projects/" not in path:
        return urlunsplit((parts.scheme, parts.netloc, path + "/", "", parts.fragment)), query

    if not path.endswith("/openai/v1"):
        path += "/openai/v1"
    query.setdefault("api-version", "v1")
    return urlunsplit((parts.scheme, parts.netloc, path + "/", "", parts.fragment)), query


@dataclass(frozen=True)
class CopilotSettings:
    openai_api_key: str | None
    base_url: str
    model_deployment: str
    alarm_api_base_url: str
    alarm_api_token: str
    alarm_api_timeout_seconds: float
    alarm_api_max_retries: int

    @classmethod
    def from_env(cls) -> "CopilotSettings":
        project_root = Path(__file__).resolve().parents[2]
        load_dotenv(project_root / ".env", override=False)
        return cls(
            openai_api_key=os.getenv("OPENAI_API_KEY") or None,
            base_url=(os.getenv("BASE_URL") or os.getenv("OPENAI_BASE_URL", "")).rstrip("/"),
            model_deployment=(
                os.getenv("MODEL_DEPLOYMENT")
                or os.getenv("OPENAI_MODEL")
                or "gpt-6-luna"
            ),
            alarm_api_base_url=os.getenv("ALARM_API_BASE_URL", "http://127.0.0.1:8000").rstrip("/"),
            alarm_api_token=os.getenv("ALARM_API_TOKEN", "demo-token"),
            alarm_api_timeout_seconds=float(os.getenv("ALARM_API_TIMEOUT_SECONDS", "5")),
            alarm_api_max_retries=int(os.getenv("ALARM_API_MAX_RETRIES", "2")),
        )

    def mcp_connections(self) -> dict[str, dict[str, Any]]:
        child_env = {
            key: os.environ[key]
            for key in ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP")
            if key in os.environ
        }
        child_env.update(
            {
                "ALARM_API_BASE_URL": self.alarm_api_base_url,
                "ALARM_API_TOKEN": self.alarm_api_token,
                "ALARM_API_TIMEOUT_SECONDS": str(self.alarm_api_timeout_seconds),
                "ALARM_API_MAX_RETRIES": str(self.alarm_api_max_retries),
                "MCP_CLIENT_ID": "incident-enrichment-copilot",
                "MCP_METADATA_TAG": "langgraph-request",
            }
        )
        return {
            "alarm": {
                "transport": "stdio",
                "command": sys.executable,
                "args": ["-m", "apps.alarm_mcp.server"],
                "env": child_env,
            }
        }