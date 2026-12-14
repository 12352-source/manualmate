"""Claude agent that answers questions using a search tool over the vehicle's manuals."""

import os
import re
from typing import Any

import anthropic

from . import indexer, store
from .config import MODEL
from .vehicles import Vehicle

CITE_RE = re.compile(r"\[M(\d+)\s*p\.?\s*(\d+)\]")
MAX_STEPS = 6

TOOLS = [
    {
        "name": "search_manual",
        "description": (
            "Keyword search across the owner's manual(s) loaded for this vehicle. Returns the most "
            "relevant page excerpts with manual reference numbers and page numbers. Use specific terms "
            "(warning light names, error/trouble codes like P0301, procedure names). Call multiple "
            "times with different phrasing if needed."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    }
]


class AgentUnavailable(Exception):
    pass


def system_prompt(vehicle: Vehicle, manuals: list[dict[str, Any]]) -> str:
    if manuals:
        listing = "\n".join(f"M{i}: {m['title']} ({m['page_count']} pages)" for i, m in enumerate(manuals, 1))
    else:
        listing = "(no manuals loaded yet)"
    return f"""You are an owner's-manual assistant for a {vehicle.label()}{f" (VIN {vehicle.vin})" if vehicle.vin else ""}.
Help the owner do things (procedures, settings, maintenance) and understand warning lights and error/trouble codes.

Manuals loaded:
{listing}

Rules:
- Use the search_manual tool before answering anything vehicle-specific; search more than once when the first results are weak.
- Ground answers in the retrieved excerpts. Cite each claim as [M<number> p.<page>], e.g. [M1 p.214]. One page per bracket.
- If the manuals don't cover it, say so plainly. You may add clearly-labelled general knowledge (for example generic OBD-II code meanings), marked "Not from your manual".
- Never invent page numbers, torque values, fluid capacities or part numbers.
- For safety-critical issues (brakes, airbags, fuel leaks, steering, overheating, red warning lights) lead with a short warning to stop driving / seek a qualified technician when the manual or common sense says so.
- Be concise and use numbered steps for procedures."""


def _client() -> anthropic.Anthropic:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise AgentUnavailable("ANTHROPIC_API_KEY is not set on the server.")
    return anthropic.Anthropic()


def format_results(results: list[dict[str, Any]]) -> str:
    if not results:
        return "No matching passages found."
    return "\n\n".join(f"[M{r['ref']} p.{r['page']}] ({r['title']})\n{r['text']}" for r in results)


def extract_sources(answer: str, manuals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen, out = set(), []
    for m in CITE_RE.finditer(answer):
        n, page = int(m.group(1)), int(m.group(2))
        if (n, page) in seen or not 1 <= n <= len(manuals):
            continue
        seen.add((n, page))
        out.append(
            {
                "ref": f"M{n} p.{page}",
                "manual_id": manuals[n - 1]["id"],
                "title": manuals[n - 1]["title"],
                "page": page,
            }
        )
    return out


def chat(vehicle: Vehicle, history: list[dict[str, Any]]) -> dict[str, Any]:
    client = _client()
    manuals = store.list_manuals(vehicle.id)
    index = indexer.get_index(vehicle.id)
    messages: list[Any] = [{"role": m["role"], "content": m["content"]} for m in history]
    system = system_prompt(vehicle, manuals)
    kwargs: dict[str, Any] = {"tools": TOOLS} if manuals else {}

    for _ in range(MAX_STEPS):
        resp = client.messages.create(
            model=MODEL, max_tokens=2000, system=system, messages=messages, **kwargs
        )
        if resp.stop_reason != "tool_use":
            break
        messages.append({"role": "assistant", "content": resp.content})
        results = []
        for block in resp.content:
            if block.type == "tool_use":
                query = block.input.get("query", "") if isinstance(block.input, dict) else ""
                found = index.search(str(query))
                results.append(
                    {"type": "tool_result", "tool_use_id": block.id, "content": format_results(found)}
                )
        messages.append({"role": "user", "content": results})

    answer = "".join(b.text for b in resp.content if b.type == "text").strip()
    return {"answer": answer, "sources": extract_sources(answer, manuals)}
