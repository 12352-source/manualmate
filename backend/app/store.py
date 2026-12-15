"""File-based storage: vehicles.json, manuals/<id>.pdf and manuals/<id>.json (extracted pages)."""

import io
import json
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from .config import DATA_DIR, MANUAL_DIR
from .vehicles import Vehicle

_lock = threading.Lock()
_VEH = DATA_DIR / "vehicles.json"


def _load() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(_VEH.read_text("utf-8")) if _VEH.exists() else {}
    return data


def save_vehicle(v: Vehicle) -> Vehicle:
    with _lock:
        data = _load()
        for d in data.values():  # reuse an identical vehicle
            if (d["year"], d["make"].lower(), d["model"].lower(), d["trim"].lower(), d["vin"]) == (
                v.year,
                v.make.lower(),
                v.model.lower(),
                v.trim.lower(),
                v.vin,
            ):
                return Vehicle(**d)
        v.id = uuid.uuid4().hex[:10]
        data[v.id] = v.to_dict()
        _VEH.write_text(json.dumps(data, indent=1), "utf-8")
        return v


def get_vehicle(vid: str) -> Vehicle | None:
    d = _load().get(vid)
    return Vehicle(**d) if d else None


def list_vehicles() -> list[dict[str, Any]]:
    """Saved vehicles with how many manuals each has, sorted by name."""
    counts: dict[str, int] = {}
    for path in MANUAL_DIR.glob("*.json"):
        vid = _meta(path)["vehicle_id"]
        counts[vid] = counts.get(vid, 0) + 1
    out = [{**d, "manual_count": counts.get(vid, 0)} for vid, d in _load().items()]
    return sorted(out, key=lambda d: (d["make"].lower(), d["model"].lower(), d["year"], d["trim"].lower()))


def delete_vehicle(vid: str) -> bool:
    """Remove a vehicle and all of its manuals (PDF + extracted text). Returns False if it did not exist."""
    with _lock:
        data = _load()
        if vid not in data:
            return False
        for m in list_manuals(vid):
            delete_manual(m["id"])
        del data[vid]
        _VEH.write_text(json.dumps(data, indent=1), "utf-8")
    return True


def extract_pages(pdf: bytes) -> list[str]:
    reader = PdfReader(io.BytesIO(pdf))
    pages = []
    for p in reader.pages:
        try:
            pages.append((p.extract_text() or "").strip())
        except Exception:
            pages.append("")
    return pages


def add_manual(vehicle_id: str, title: str, pdf: bytes, source: str) -> dict[str, Any]:
    if not pdf.startswith(b"%PDF"):
        raise ValueError("File is not a PDF.")
    pages = extract_pages(pdf)
    mid = uuid.uuid4().hex[:10]
    meta = {
        "id": mid,
        "vehicle_id": vehicle_id,
        "title": title,
        "source": source,
        "created": datetime.now(UTC).isoformat(),
        "page_count": len(pages),
        "text_pages": sum(1 for p in pages if p),
    }
    (MANUAL_DIR / f"{mid}.pdf").write_bytes(pdf)
    (MANUAL_DIR / f"{mid}.json").write_text(json.dumps({**meta, "pages": pages}), "utf-8")
    return meta


def _meta(path: Path) -> dict[str, Any]:
    d: dict[str, Any] = json.loads(path.read_text("utf-8"))
    d.pop("pages", None)
    return d


def list_manuals(vehicle_id: str) -> list[dict[str, Any]]:
    out = [m for m in (_meta(p) for p in MANUAL_DIR.glob("*.json")) if m["vehicle_id"] == vehicle_id]
    return sorted(out, key=lambda m: m["created"])


def get_manual_pages(mid: str) -> list[str]:
    pages: list[str] = json.loads((MANUAL_DIR / f"{mid}.json").read_text("utf-8"))["pages"]
    return pages


def get_manual(mid: str) -> dict[str, Any] | None:
    p = MANUAL_DIR / f"{mid}.json"
    return _meta(p) if p.exists() else None


def delete_manual(mid: str) -> None:
    for ext in ("pdf", "json"):
        (MANUAL_DIR / f"{mid}.{ext}").unlink(missing_ok=True)
