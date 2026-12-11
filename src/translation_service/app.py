"""The service's faces: HTTP (with OpenAPI, for Open WebUI and plain callers) and MCP over streamable HTTP at /mcp
(for Claude Code and other harnesses). Both call the same Translator.

Settings (environment): GATEWAY_BASE (the LiteLLM gateway's /v1), GATEWAY_KEY, TRANSLATE_MODEL (alias, default
`translate`), CONCURRENCY (default 4), MCP_ALLOWED_HOSTS (comma-separated Host values the MCP endpoint answers;
empty turns the DNS-rebinding check off).
"""

import contextlib
import os
from typing import Literal

from fastapi import FastAPI, HTTPException
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field

from .engine import Engine
from .languages import LANGUAGES
from .service import Translator

Format = Literal["markdown", "text"]


def _translator() -> Translator:
    engine = Engine(
        os.environ.get("GATEWAY_BASE", "http://127.0.0.1:4001/v1"),
        os.environ.get("GATEWAY_KEY", ""),
        os.environ.get("TRANSLATE_MODEL", "translate"),
    )
    return Translator(engine, int(os.environ.get("CONCURRENCY", "4")))


translator = _translator()
mcp = MCPServer(
    "translation",
    instructions="Translate whole documents (Markdown or plain text) between languages. Pass the whole text in one "
    "call: the service splits, translates and reassembles it, keeping Markdown, links and code intact.",
)


@mcp.tool()
async def translate(text: str, target: str, source: str, format: Format = "markdown") -> dict:
    """Translate a whole document. `source` and `target` are ISO 639-1 codes (`languages` lists them). Returns the
    translation and a report: units sent, retries, sentences that failed a check (kept, never dropped), and which
    engine answered."""
    out, report = await translator.translate(text, target, source, format)
    return {"translation": out, "report": report.as_dict()}


@mcp.tool()
def languages() -> dict[str, str]:
    """The supported language codes and names."""
    return LANGUAGES


hosts = [h for h in os.environ.get("MCP_ALLOWED_HOSTS", "").split(",") if h]
security = TransportSecuritySettings(enable_dns_rebinding_protection=bool(hosts), allowed_hosts=hosts)
mcp_app = mcp.streamable_http_app(
    streamable_http_path="/mcp", stateless_http=True, json_response=True, transport_security=security, host="0.0.0.0"
)


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    async with mcp.session_manager.run():
        yield
    await translator.engine.aclose()


app = FastAPI(
    title="translation-service",
    version="0.1.0",
    lifespan=lifespan,
    description="Whole documents in, assembled translation and a report out (RFC-0018).",
)


class TranslateRequest(BaseModel):
    text: str = Field(description="The whole document")
    target: str = Field(description="Target language, ISO 639-1")
    source: str = Field(description="Source language, ISO 639-1")
    format: Format = "markdown"


class TranslateResponse(BaseModel):
    translation: str
    report: dict


@app.post(
    "/v1/translate", response_model=TranslateResponse, operation_id="translate", summary="Translate a whole document"
)
async def http_translate(req: TranslateRequest) -> TranslateResponse:
    try:
        out, report = await translator.translate(req.text, req.target, req.source, req.format)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return TranslateResponse(translation=out, report=report.as_dict())


@app.get("/v1/languages", operation_id="languages", summary="Supported languages")
def http_languages() -> dict[str, str]:
    return LANGUAGES


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.mount("/", mcp_app)
