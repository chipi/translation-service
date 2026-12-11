"""The service's faces: HTTP (with OpenAPI, for Open WebUI and plain callers) and MCP over streamable HTTP at /mcp
(for Claude Code and other harnesses). Both call the same Translator.

Settings (environment): GATEWAY_BASE (the LiteLLM gateway's /v1), GATEWAY_KEY, TRANSLATE_MODEL (alias, default
`translate`), CONCURRENCY (default 4), MCP_ALLOWED_HOSTS (comma-separated Host values the MCP endpoint answers;
empty turns the DNS-rebinding check off).
"""

import asyncio
import contextlib
import os
from typing import Literal

from fastapi import FastAPI, HTTPException
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field

from . import glossary as gl
from .detect import detect
from .editor import Editor
from .engine import Engine
from .jobs import Jobs
from .languages import LANGUAGES, name
from .service import Translator

Format = Literal["markdown", "text"]


def _translator() -> Translator:
    base, key = os.environ.get("GATEWAY_BASE", "http://127.0.0.1:4001/v1"), os.environ.get("GATEWAY_KEY", "")
    engine = Engine(base, key, os.environ.get("TRANSLATE_MODEL", "translate"))
    editor_model = os.environ.get("EDITOR_MODEL", "translate-editor")
    editor = Editor(base, key, editor_model) if editor_model else None
    return Translator(engine, int(os.environ.get("CONCURRENCY", "4")), editor)


class GlossaryEntry(BaseModel):
    term: str = Field(description="The term as the source text writes it")
    translation: str = Field(description="Its one translation in the target language")
    variants: list[str] = Field(default_factory=list, description="Other accepted target forms, e.g. inflections")


translator = _translator()
jobs = Jobs(translator)
# How long one call waits for a translation before it answers with the job's progress: under the harnesses' tool
# timeouts (LibreChat's is 600 s here), so a long document takes a follow-up translation_result call or two.
WAIT_SECONDS = float(os.environ.get("TOOL_WAIT_SECONDS", "240"))
mcp = MCPServer(
    "translation",
    instructions="Translate whole documents (Markdown or plain text) between languages. Pass the whole text in one "
    "call: the service splits, translates and reassembles it, keeping Markdown, links and code intact. A long "
    "document may come back as status 'running' with a job_id: call translation_result with it until it is done.",
)


async def _start(
    text: str,
    target: str,
    source: str | None,
    fmt: str,
    wait: float,
    glossary: list[GlossaryEntry] | None = None,
) -> dict:
    # Validate before starting, so a bad language code or glossary is an error now, not a failed job later.
    name(target)
    if source:
        name(source)
    entries = gl.parse([g.model_dump() for g in glossary or []])
    job = jobs.start(text, target, source, fmt, entries)
    return await jobs.wait(job.id, wait)


@mcp.tool()
async def translate(
    text: str,
    target: str,
    source: str | None = None,
    format: Format = "markdown",
    glossary: list[GlossaryEntry] | None = None,
) -> dict:
    """Translate a whole document. `target` and `source` are ISO 639-1 codes (`languages` lists them); leave `source`
    out to have it detected.

    `glossary` (optional): terms with one fixed translation, for work on a site or a book, e.g.
    [{"term": "launch window", "translation": "Startfenster", "variants": ["Startfensters"]}]. Each term goes to the
    engine where the text uses it, and a sentence that still misses it is repaired by an editor model. Leave it out
    for ad-hoc text.

    Returns status 'done' with the translation and a report (source language, the glossary used, term misses,
    editor repairs, sentences that failed a check, kept and never dropped, and which engine answered), or, for a long
    document still in progress, status 'running' with a job_id for translation_result."""
    return await _start(text, target, source, format, WAIT_SECONDS, glossary)


@mcp.tool()
async def translation_result(job_id: str) -> dict:
    """Wait for a translation that `translate` answered as 'running': the same answer, 'done' with the translation or
    'running' with its progress."""
    return await jobs.wait(job_id, WAIT_SECONDS)


@mcp.tool()
async def detect_language(text: str, format: Format = "markdown") -> dict:
    """The language a document is written in (ISO 639-1) and how sure the detector is (0 to 1); `language` is null
    when it cannot tell."""
    code, confidence = await asyncio.to_thread(detect, text, format)
    return {"language": code, "confidence": round(confidence, 2)}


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
    if translator.editor:
        await translator.editor.aclose()


app = FastAPI(
    title="translation-service",
    version="0.1.0",
    lifespan=lifespan,
    description="Whole documents in, assembled translation and a report out (RFC-0018).",
)


class TranslateRequest(BaseModel):
    text: str = Field(description="The whole document")
    target: str = Field(description="Target language, ISO 639-1")
    source: str | None = Field(None, description="Source language, ISO 639-1; detected when left out")
    format: Format = "markdown"
    glossary: list[GlossaryEntry] | None = Field(None, description="Terms with one fixed translation (optional)")


class DetectRequest(BaseModel):
    text: str
    format: Format = "markdown"


class TranslateResponse(BaseModel):
    job_id: str
    status: Literal["done", "running"]
    translation: str | None = None
    report: dict | None = None
    units_done: int | None = None
    units: int | None = None
    seconds: float | None = None
    next: str | None = None


@app.post(
    "/v1/translate", response_model=TranslateResponse, operation_id="translate", summary="Translate a whole document"
)
async def http_translate(req: TranslateRequest, wait: float = WAIT_SECONDS) -> dict:
    """Waits up to `wait` seconds; a long document answers 'running' with a job_id for GET /v1/jobs/{job_id}."""
    try:
        return await _start(req.text, req.target, req.source, req.format, wait, req.glossary)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get(
    "/v1/jobs/{job_id}",
    response_model=TranslateResponse,
    operation_id="translation_result",
    summary="Wait for a running translation",
)
async def http_job(job_id: str, wait: float = WAIT_SECONDS) -> dict:
    try:
        return await jobs.wait(job_id, wait)
    except KeyError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/v1/detect", operation_id="detect_language", summary="Detect a document's language")
async def http_detect(req: DetectRequest) -> dict:
    code, confidence = await asyncio.to_thread(detect, req.text, req.format)
    return {"language": code, "confidence": round(confidence, 2)}


@app.get("/v1/languages", operation_id="languages", summary="Supported languages")
def http_languages() -> dict[str, str]:
    return LANGUAGES


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.mount("/", mcp_app)
