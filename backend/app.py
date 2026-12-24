import asyncio
import base64
import io
import json
import secrets
import sqlite3
import time
from contextlib import closing
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.engine import DATA, HOST, ROOT, Job, generate, log, memory, swap_used, tags

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
lock = asyncio.Lock()


def sql(query, *args):
    with closing(sqlite3.connect(DATA / "history.db")) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA secure_delete=ON")
        return [dict(r) for r in db.execute(query, args)]


sql("""CREATE TABLE IF NOT EXISTS turns(
id INTEGER PRIMARY KEY,chat TEXT,prompt TEXT,answer TEXT,file TEXT,image TEXT,model TEXT,seconds REAL,tps REAL)""")
sql("CREATE INDEX IF NOT EXISTS chat_index ON turns(chat,id)")


@app.middleware("http")
async def local(req: Request, next):
    if req.method != "GET":
        if (
            req.headers.get("origin")
            not in (None, "http://" + req.headers.get("host", ""))
            or req.headers.get("x-aryan") != "1"
        ):
            return JSONResponse({"detail": "Local requests only"}, 403)
        limit = 11500000 if req.url.path == "/api/files" else 150000
        size = req.headers.get("content-length", "0" if req.method == "DELETE" else "")
        if not size.isdigit() or int(size) > limit:
            return JSONResponse({"detail": "Request too large"}, 413)
    response = await next(req)
    response.headers.update(
        {
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        }
    )
    return response


class Upload(BaseModel):
    kind: Literal["text", "image"]
    payload: str = Field(min_length=1, max_length=11200000)


@app.post("/api/files")
def upload(f: Upload):
    try:
        raw = base64.b64decode(f.payload, validate=True)
        key = secrets.token_hex(16)
        if f.kind == "text":
            if len(raw) > 64000 or b"\0" in raw:
                raise ValueError()
            (DATA / (key + ".txt")).write_text(raw.decode("utf-8-sig"))
            return key + ".txt"
        with Image.open(io.BytesIO(raw), formats=["PNG", "JPEG", "WEBP"]) as im:
            if im.width * im.height > 20000000:
                raise ValueError()
            im.thumbnail((1024, 1024))
            clean = ImageOps.exif_transpose(im).convert("RGB")
            clean.info.clear()
            clean.save(DATA / (key + ".png"))
        return key + ".png"
    except (OSError, ValueError, Image.DecompressionBombError, SyntaxError):
        raise HTTPException(
            422, "Use UTF-8 text up to 64 KB or PNG/JPEG/WebP up to 20 MP."
        )


@app.get("/api/images/{key}")
def image(key: str):
    import re

    if not re.fullmatch(r"[a-f0-9]{32}\.png", key) or not (DATA / key).is_file():
        raise HTTPException(404)
    return FileResponse(DATA / key)


@app.get("/api/status")
async def status():
    try:
        async with httpx.AsyncClient(base_url=HOST, trust_env=False) as client:
            models = await tags(client)
    except httpx.HTTPError:
        models = []
    return dict(
        **memory(),
        busy=lock.locked(),
        models=models,
        mini=(DATA / "mini_gpt.pt").exists(),
    )


@app.get("/api/chats")
def chats():
    return sql(
        "SELECT chat,substr(prompt,1,70) title FROM turns JOIN (SELECT min(id) first,max(id) last FROM turns GROUP BY chat) ON id=first ORDER BY last DESC"
    )


@app.get("/api/chats/{chat}")
def history(chat: str):
    return sql("SELECT * FROM turns WHERE chat=? ORDER BY id", chat)


@app.delete("/api/chats/{chat}")
async def delete(chat: str):
    if lock.locked():
        raise HTTPException(409, "Wait for generation to finish.")
    rows = history(chat)
    sql("DELETE FROM turns WHERE chat=?", chat)
    for row in rows:
        for key in (row["file"], row["image"]):
            remove_unused(key)
    return {"deleted": len(rows)}


def remove_unused(key):
    if key and not sql("SELECT 1 FROM turns WHERE file=? OR image=?", key, key):
        (DATA / key).unlink(missing_ok=True)


async def run(j, rows, queue, retry):
    started = time.monotonic()
    result = {"answer": "", "image": None, "tps": None}
    try:
        async with asyncio.timeout(600):
            async for part in generate(j, rows):
                result["answer"] += part.get("text", "")
                result.update({k: v for k, v in part.items() if k != "text"})
                queue.put_nowait(part)
        if not (result["answer"] or result["image"]):
            raise ValueError(
                "No visible output. Reduce reasoning effort or increase context."
            )
        seconds = round(time.monotonic() - started, 2)
        values = (
            j.chat,
            j.prompt,
            result["answer"],
            j.file,
            result["image"],
            result["model"],
            seconds,
            result["tps"],
        )
        if j.retry:
            sql(
                "UPDATE turns SET chat=?, prompt=?,answer=?,file=?,image=?,model=?,seconds=?,tps=? WHERE id=?",
                *values,
                retry["id"],
            )
            remove_unused(retry["image"])
        else:
            sql(
                "INSERT INTO turns(chat,prompt,answer,file,image,model,seconds,tps) VALUES(?,?,?,?,?,?,?,?)",
                *values,
            )
        queue.put_nowait(dict(done=True, seconds=seconds))
    except ValueError as e:
        queue.put_nowait(dict(error=str(e)))
    except Exception:
        log.exception("Inference failed")
        queue.put_nowait(
            dict(
                error="Generation failed. Check server logs, installed models and available memory."
            )
        )
    finally:
        queue.put_nowait(None)


@app.post("/api/chat")
async def chat(j: Job, request: Request):
    if lock.locked():
        raise HTTPException(409, "Another generation is running.")
    if j.file and not (DATA / j.file).is_file():
        raise HTTPException(404, "Missing attachment.")
    rows = history(j.chat)
    retry = None
    if j.retry:
        if not rows or (rows[-1]["prompt"], rows[-1]["file"]) != (j.prompt, j.file):
            raise HTTPException(409, "Reload conversation before retrying.")
        retry = rows.pop()

    async def stream():
        async with lock:
            queue = asyncio.Queue()
            task = asyncio.create_task(run(j, rows, queue, retry))
            swap = swap_used()
            next_check = 0
            try:
                while True:
                    if await request.is_disconnected():
                        break
                    if time.monotonic() >= next_check:
                        next_check = time.monotonic() + 0.25
                        ram = memory()
                        current_swap = swap_used()
                        if (
                            ram["pressure"] >= 4
                            or ram["available"] < 0.45
                            or (
                                swap is not None
                                and current_swap is not None
                                and current_swap - swap > 2 * 1024**3
                            )
                        ):
                            yield (
                                json.dumps(
                                    {
                                        "error": "Stopped for memory pressure. Close other apps and retry."
                                    }
                                )
                                + "\n"
                            )
                            break
                    try:
                        event = await asyncio.wait_for(queue.get(), 0.35)
                    except TimeoutError:
                        continue
                    if event is None:
                        break
                    yield json.dumps(event) + "\n"
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    return StreamingResponse(stream(), media_type="application/x-ndjson")


app.mount("/", StaticFiles(directory=ROOT / "web/dist", html=True, check_dir=False))
