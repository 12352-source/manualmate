import ipaddress
import socket
from typing import Any
from urllib.parse import urljoin, urlparse

import anthropic
import httpx
import markdown
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import agent, indexer, providers, store, vehicles
from .config import DOCS_DIR, FRONTEND_DIR, MANUAL_DIR, MAX_PDF_BYTES
from .vehicles import Vehicle, VehicleLookupError

app = FastAPI(
    title="ManualMate", docs_url=None, redoc_url=None, openapi_url=None
)  # /docs serves the project docs


class VinIn(BaseModel):
    vin: str


class VehicleIn(BaseModel):
    year: int
    make: str
    model: str
    trim: str = ""


class UrlIn(BaseModel):
    url: str
    title: str = ""


class ChatMsg(BaseModel):
    role: str
    content: str


class ChatIn(BaseModel):
    messages: list[ChatMsg]


def _vehicle(vid: str) -> Vehicle:
    v = store.get_vehicle(vid)
    if not v:
        raise HTTPException(404, "Vehicle not found")
    return v


@app.get("/api/makes")
async def makes() -> list[str]:
    try:
        return await vehicles.list_makes()
    except VehicleLookupError as e:
        raise HTTPException(502, str(e)) from e


@app.get("/api/models")
async def models(make: str, year: int) -> list[str]:
    try:
        return await vehicles.list_models(make, year)
    except VehicleLookupError as e:
        raise HTTPException(502, str(e)) from e


@app.post("/api/vehicles/decode-vin")
async def decode_vin(body: VinIn) -> dict[str, Any]:
    try:
        v = await vehicles.decode_vin(body.vin)
    except VehicleLookupError as e:
        raise HTTPException(400, str(e)) from e
    return store.save_vehicle(v).to_dict()


@app.post("/api/vehicles")
def create_vehicle(body: VehicleIn) -> dict[str, Any]:
    if not body.make.strip() or not body.model.strip():
        raise HTTPException(400, "Make and model are required")
    v = Vehicle(year=body.year, make=body.make.strip(), model=body.model.strip(), trim=body.trim.strip())
    return store.save_vehicle(v).to_dict()


@app.get("/api/vehicles")
def list_vehicles() -> list[dict[str, Any]]:
    return store.list_vehicles()


@app.delete("/api/vehicles/{vid}")
def delete_vehicle(vid: str) -> dict[str, bool]:
    if not store.delete_vehicle(vid):
        raise HTTPException(404, "Vehicle not found")
    indexer.forget(vid)
    return {"ok": True}


@app.get("/api/vehicles/{vid}")
def get_vehicle(vid: str) -> dict[str, Any]:
    return _vehicle(vid).to_dict()


@app.get("/api/vehicles/{vid}/candidates")
async def candidates(vid: str) -> list[dict[str, Any]]:
    return [r.to_dict() for r in await providers.find_candidates(_vehicle(vid))]


@app.get("/api/vehicles/{vid}/manuals")
def list_manuals(vid: str) -> list[dict[str, Any]]:
    _vehicle(vid)
    return store.list_manuals(vid)


@app.post("/api/vehicles/{vid}/manuals/upload")
async def upload_manual(vid: str, file: UploadFile = File(...), title: str = Form("")) -> dict[str, Any]:
    v = _vehicle(vid)
    data = await file.read()
    if len(data) > MAX_PDF_BYTES:
        raise HTTPException(413, "PDF too large")
    try:
        return store.add_manual(vid, title or file.filename or f"{v.label()} manual", data, "upload")
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


def _check_public_host(url: str) -> None:
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise HTTPException(400, "Only http(s) URLs are allowed")
    try:
        infos = socket.getaddrinfo(p.hostname, None)
    except socket.gaierror:
        raise HTTPException(400, "Could not resolve host") from None
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise HTTPException(400, "URL points to a non-public address")


@app.post("/api/vehicles/{vid}/manuals/from-url")
def import_manual(vid: str, body: UrlIn) -> dict[str, Any]:
    v = _vehicle(vid)
    url = body.url.strip()
    buf = bytearray()
    with httpx.Client(timeout=60, follow_redirects=False, headers={"User-Agent": "ManualMate/1.0"}) as c:
        for _ in range(5):  # follow redirects manually so every hop is checked
            _check_public_host(url)
            try:
                with c.stream("GET", url) as r:
                    if r.is_redirect:
                        location = r.headers.get("location")
                        if not location:
                            raise HTTPException(
                                502,
                                f"Server answered {r.status_code} without a redirect target; try a direct PDF link",
                            )
                        url = urljoin(url, location)
                        continue
                    r.raise_for_status()
                    for chunk in r.iter_bytes():
                        buf.extend(chunk)
                        if len(buf) > MAX_PDF_BYTES:
                            raise HTTPException(413, "PDF too large")
                    break
            except httpx.HTTPError as e:
                raise HTTPException(502, f"Download failed: {e}") from e
        else:
            raise HTTPException(400, "Too many redirects")
    try:
        return store.add_manual(vid, body.title or f"{v.label()} owner's manual", bytes(buf), body.url)
    except ValueError:
        raise HTTPException(
            400, "That URL did not return a PDF. Open the page, download the PDF, and upload it instead."
        ) from None


@app.get("/api/manuals/{mid}/pdf")
def manual_pdf(mid: str) -> FileResponse:
    if not store.get_manual(mid):
        raise HTTPException(404, "Manual not found")
    return FileResponse(MANUAL_DIR / f"{mid}.pdf", media_type="application/pdf")


@app.delete("/api/manuals/{mid}")
def delete_manual(mid: str) -> dict[str, bool]:
    store.delete_manual(mid)
    return {"ok": True}


@app.post("/api/vehicles/{vid}/chat")
def chat(vid: str, body: ChatIn) -> dict[str, Any]:
    v = _vehicle(vid)
    if not body.messages or body.messages[-1].role != "user":
        raise HTTPException(400, "Last message must be from the user")
    try:
        return agent.chat(v, [m.model_dump() for m in body.messages])
    except agent.AgentUnavailable as e:
        raise HTTPException(503, str(e)) from e
    except anthropic.APIError as e:
        raise HTTPException(502, f"AI service error: {e}") from e


DOC_NAMES = ("README", "PROTOTYPE", "STATUS", "HANDOFF")
DOC_STYLE = (
    "body{font:15px/1.5 system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;color:#1c2430}"
    "code,pre{background:#f1f3f7;border-radius:4px}pre{padding:.7rem;overflow:auto}code{padding:0 .25rem}"
    "table{border-collapse:collapse}td,th{border:1px solid #d9dee6;padding:.3rem .6rem}nav a{margin-right:1rem}"
)


def _doc_page(title: str, body: str) -> HTMLResponse:
    nav = "".join(f'<a href="/docs/{n}">{n}</a>' for n in DOC_NAMES if (DOCS_DIR / f"{n}.md").exists())
    page = (
        f"<!doctype html><meta charset=utf-8><title>{title} - ManualMate docs</title><style>{DOC_STYLE}</style>"
        f'<nav><a href="/">App</a><a href="/docs">Docs</a>{nav}</nav>{body}'
    )
    return HTMLResponse(page)


@app.get("/docs", response_class=HTMLResponse)
def docs_index() -> HTMLResponse:
    items = "".join(
        f'<li><a href="/docs/{n}">{n}</a></li>' for n in DOC_NAMES if (DOCS_DIR / f"{n}.md").exists()
    )
    note = (
        "<p><b>Prototype.</b> Uploaded manuals and vehicles are stored on this instance only and are reset "
        "when it scales to zero or restarts. Do not upload anything you cannot afford to lose or are not "
        "permitted to share.</p>"
    )
    return _doc_page("Docs", f"<h1>ManualMate docs</h1>{note}<ul>{items}</ul>")


@app.get("/docs/{name}", response_class=HTMLResponse)
def docs_page(name: str) -> HTMLResponse:
    path = DOCS_DIR / f"{name}.md"
    if name not in DOC_NAMES or not path.is_file():
        raise HTTPException(404, "No such document")
    body = markdown.markdown(path.read_text("utf-8"), extensions=["fenced_code", "tables"])
    return _doc_page(name, body)


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
