"""Pluggable manual providers.

A provider turns a Vehicle into candidate manuals. There is no free universal
owner-manual API, so the built-in provider returns links to official
manufacturer portals / a targeted search; the user then imports the PDF by URL
or upload. Add a licensed-feed provider by implementing ManualProvider.
"""

from dataclasses import asdict, dataclass
from typing import Any, Protocol
from urllib.parse import quote_plus

from .vehicles import Vehicle


@dataclass
class ManualRef:
    title: str
    url: str
    source: str
    kind: str  # "pdf" = directly importable, "portal" = open in browser

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ManualProvider(Protocol):
    async def find(self, vehicle: Vehicle) -> list[ManualRef]: ...


# Best-effort official portals; manufacturers move these, so treat as starting points.
PORTALS = {
    "toyota": "https://www.toyota.com/owners/resources/owners-manuals",
    "honda": "https://owners.honda.com/vehicle-information/manuals",
    "nissan": "https://www.nissanusa.com/ownership/manuals-guides.html",
    "chevrolet": "https://www.chevrolet.com/support/vehicle/manuals-warranties",
    "ford": "https://www.ford.com/support/owner-manuals/",
}


class ManufacturerPortalProvider:
    async def find(self, vehicle: Vehicle) -> list[ManualRef]:
        label = vehicle.label()
        out: list[ManualRef] = []
        portal = PORTALS.get(vehicle.make.lower())
        if portal:
            out.append(
                ManualRef(
                    f"{vehicle.make} official owner manual portal",
                    portal,
                    f"{vehicle.make} (official)",
                    "portal",
                )
            )
        q = quote_plus(f"{label} owner's manual pdf")
        out.append(
            ManualRef(
                f"Search: {label} owner's manual PDF",
                f"https://duckduckgo.com/?q={q}",
                "Web search",
                "portal",
            )
        )
        return out


PROVIDERS: list[ManualProvider] = [ManufacturerPortalProvider()]


async def find_candidates(vehicle: Vehicle) -> list[ManualRef]:
    refs: list[ManualRef] = []
    for p in PROVIDERS:
        refs.extend(await p.find(vehicle))
    return refs
