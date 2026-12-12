import asyncio
import os
import re
from typing import Annotated, Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from app.export.archive import create_archive
from app.llm.openrouter import OpenRouterError, generate_runbook
from app.parsers import analyze_file

load_dotenv()


def _positive_int_env(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError as error:
        raise RuntimeError(f"{name} must be a positive integer.") from error
    if parsed <= 0:
        raise RuntimeError(f"{name} must be a positive integer.")
    return parsed


MAX_FILES = 5
MAX_FILE_BYTES = _positive_int_env("MAX_UPLOAD_BYTES", 1024 * 1024)
MAX_TOTAL_UPLOAD_BYTES = _positive_int_env("MAX_TOTAL_UPLOAD_BYTES", 3 * 1024 * 1024)
MAX_REQUEST_BODY_BYTES = MAX_TOTAL_UPLOAD_BYTES + 64 * 1024
MAX_CONCURRENT_GENERATIONS = _positive_int_env("MAX_CONCURRENT_GENERATIONS", 2)
GENERATION_SEMAPHORE = asyncio.Semaphore(MAX_CONCURRENT_GENERATIONS)
BODY_LIMITED_PATHS = {"/api/generate", "/api/export/zip"}
ALLOWED_SUFFIXES = {".yml", ".yaml", ".conf", ".nginx", ".sh", ".bash", ".rules", ".firewall", ".env", ".txt"}
SECRET_KEY = r"[A-Za-z0-9_.-]*(?:SECRET|TOKEN|PASSWORD|PASSWD|API[_-]?KEY|PRIVATE[_-]?KEY|CREDENTIAL)[A-Za-z0-9_.-]*"
SECRET_LINE = re.compile(
    rf"(?im)^(\s*(?:export\s+)?{SECRET_KEY}\s*[:=]\s*)(.*)$"
)

app = FastAPI(title="Runbook Generator API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class ArchiveRequest(BaseModel):
    markdown: str = Field(min_length=1, max_length=500_000)
    inventory: list[dict[str, Any]] = Field(default_factory=list, max_length=MAX_FILES)


class RequestBodyLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("path") not in BODY_LIMITED_PATHS:
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")
        if content_length:
            try:
                if int(content_length) > MAX_REQUEST_BODY_BYTES:
                    response = JSONResponse(
                        status_code=413,
                        content={"detail": "Request body exceeds the upload limit."},
                    )
                    await response(scope, receive, send)
                    return
            except ValueError:
                response = JSONResponse(
                    status_code=400,
                    content={"detail": "Invalid Content-Length header."},
                )
                await response(scope, receive, send)
                return

        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > MAX_REQUEST_BODY_BYTES:
                    raise RequestBodyTooLarge
            return message

        try:
            await self.app(scope, limited_receive, send)
        except RequestBodyTooLarge:
            response = JSONResponse(
                status_code=413,
                content={"detail": "Request body exceeds the upload limit."},
            )
            await response(scope, receive, send)


class RequestBodyTooLarge(Exception):
    pass


app.add_middleware(RequestBodyLimitMiddleware)


def redact_secrets(content: str) -> tuple[str, bool]:
    sanitized, count = SECRET_LINE.subn(r"\1[REDACTED]", content)
    sanitized, inline_count = re.subn(
        r"(?i)(--?(?:password|passwd|token|secret|api[-_]?key|access[-_]?key)\s*(?:=|\s)\s*)([^\s;]+)",
        r"\1[REDACTED]",
        sanitized,
    )
    count += inline_count
    return sanitized, count > 0


async def read_upload(upload: UploadFile) -> tuple[str, str, bool]:
    filename = (upload.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    if not filename or os.path.splitext(filename)[1].lower() not in ALLOWED_SUFFIXES:
        raise HTTPException(status_code=415, detail=f"Unsupported file type: {filename or 'unnamed'}")
    raw = await upload.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail=f"{filename} exceeds the {MAX_FILE_BYTES}-byte limit.")
    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise HTTPException(status_code=400, detail=f"{filename} must be a UTF-8 text file.") from error
    sanitized, secrets_redacted = redact_secrets(content)
    return filename, sanitized, secrets_redacted


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/generate")
async def generate(files: Annotated[list[UploadFile], File(...)]) -> dict[str, Any]:
    if not files:
        raise HTTPException(status_code=400, detail="Upload at least one configuration file.")
    if len(files) > MAX_FILES:
        raise HTTPException(status_code=413, detail=f"Upload no more than {MAX_FILES} files.")

    parsed = []
    prompt_parts = []
    secrets_redacted = False
    total_upload_bytes = 0
    for upload in files:
        filename, content, redacted = await read_upload(upload)
        total_upload_bytes += len(content.encode("utf-8"))
        if total_upload_bytes > MAX_TOTAL_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Combined uploads exceed the {MAX_TOTAL_UPLOAD_BYTES}-byte limit.",
            )
        secrets_redacted = secrets_redacted or redacted
        parsed.append(analyze_file(filename, content))
        prompt_parts.append(f"--- FILE: {filename} ---\n{content}")

    try:
        await asyncio.wait_for(GENERATION_SEMAPHORE.acquire(), timeout=0.25)
    except TimeoutError as error:
        raise HTTPException(
            status_code=503,
            detail="The generator is busy. Please retry shortly.",
            headers={"Retry-After": "5"},
        ) from error

    try:
        markdown = await generate_runbook("\n\n".join(prompt_parts))
    except OpenRouterError as error:
        headers = {"Retry-After": str(error.retry_after)} if error.retry_after else None
        raise HTTPException(
            status_code=error.status_code,
            detail=str(error),
            headers=headers,
        ) from error
    finally:
        GENERATION_SEMAPHORE.release()
    return {
        "markdown": markdown,
        "inventory": parsed,
        "secrets_redacted": secrets_redacted,
    }


@app.post("/api/export/zip")
async def export_zip(request: ArchiveRequest) -> Response:
    archive = create_archive(request.markdown, request.inventory)
    return Response(
        content=archive,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="runbook-bundle.zip"'},
    )
