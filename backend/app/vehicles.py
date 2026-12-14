"""Vehicle lookup via the free NHTSA vPIC API."""

import re
from dataclasses import asdict, dataclass
from typing import Any

import httpx

VPIC = "https://vpic.nhtsa.dot.gov/api/vehicles"
VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")
_cache: dict[str, list[str]] = {}


@dataclass
class Vehicle:
    year: int
    make: str
    model: str
    trim: str = ""
    vin: str = ""
    id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def label(self) -> str:
        return " ".join(p for p in [str(self.year), self.make, self.model, self.trim] if p)


class VehicleLookupError(Exception):
    pass


async def _get(client: httpx.AsyncClient, path: str) -> list[dict[str, Any]]:
    try:
        r = await client.get(f"{VPIC}/{path}", params={"format": "json"}, timeout=20)
        r.raise_for_status()
    except httpx.HTTPError as e:
        raise VehicleLookupError(f"NHTSA lookup failed: {e}") from e
    results: list[dict[str, Any]] = r.json().get("Results", [])
    return results


async def decode_vin(vin: str) -> Vehicle:
    vin = vin.strip().upper()
    if not VIN_RE.match(vin):
        raise VehicleLookupError("A VIN is 17 characters (letters and digits, no I, O or Q).")
    async with httpx.AsyncClient() as c:
        results = await _get(c, f"DecodeVinValues/{vin}")
    if not results:
        raise VehicleLookupError("VIN could not be decoded.")
    r = results[0]
    year, make, model = r.get("ModelYear"), r.get("Make"), r.get("Model")
    if not (year and make and model):
        raise VehicleLookupError(r.get("ErrorText") or "VIN did not decode to a year/make/model.")
    trim = (r.get("Trim") or r.get("Series") or "").strip()
    return Vehicle(year=int(year), make=make.title(), model=model, trim=trim, vin=vin)


async def list_makes() -> list[str]:
    if "makes" not in _cache:
        names: set[str] = set()
        async with httpx.AsyncClient() as c:
            for vt in ("passenger car", "truck", "multipurpose passenger vehicle (mpv)"):
                for row in await _get(c, f"GetMakesForVehicleType/{vt}"):
                    if row.get("MakeName"):
                        names.add(row["MakeName"].title())
        _cache["makes"] = sorted(names)
    return _cache["makes"]


async def list_models(make: str, year: int) -> list[str]:
    key = f"{make.lower()}|{year}"
    if key not in _cache:
        async with httpx.AsyncClient() as c:
            rows = await _get(c, f"GetModelsForMakeYear/make/{make}/modelyear/{year}")
        # NHTSA matches the make as a substring (Ford also returns Bradford, Ashford...), so keep exact makes.
        exact = [r for r in rows if str(r.get("Make_Name", "")).strip().lower() == make.strip().lower()]
        _cache[key] = sorted({r["Model_Name"] for r in exact if r.get("Model_Name")})
    return _cache[key]
