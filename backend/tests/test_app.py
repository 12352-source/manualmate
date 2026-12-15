import importlib

import pytest
from fastapi.testclient import TestClient


def make_pdf(pages: list[str]) -> bytes:
    """Hand-build a minimal multi-page text PDF."""
    objs = {1: b"<< /Type /Catalog /Pages 2 0 R >>"}
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(len(pages)))
    objs[2] = f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode()
    font = 3 + 2 * len(pages)
    for i, text in enumerate(pages):
        p, c = 3 + 2 * i, 4 + 2 * i
        stream = f"BT /F1 12 Tf 72 700 Td ({text}) Tj ET".encode()
        objs[p] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {c} 0 R "
            f"/Resources << /Font << /F1 {font} 0 R >> >> >>"
        ).encode()
        objs[c] = b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"
    objs[font] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    out, offs = b"%PDF-1.4\n", {}
    for n in sorted(objs):
        offs[n] = len(out)
        out += b"%d 0 obj\n" % n + objs[n] + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for n in sorted(objs):
        out += b"%010d 00000 n \n" % offs[n]
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, xref)
    return out


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MANUALMATE_DATA", str(tmp_path))
    import app.agent
    import app.config
    import app.indexer
    import app.main
    import app.store

    for m in (app.config, app.store, app.indexer, app.agent, app.main):
        importlib.reload(m)
    return TestClient(app.main.app)


PAGES = [
    "Tire pressure monitor reset: hold the SET button for three seconds.",
    "Trouble code P0301 means cylinder 1 misfire detected. Have the engine checked.",
    "Jump starting: connect red clamp to the positive terminal first.",
]


def setup_vehicle(client):
    v = client.post(
        "/api/vehicles", json={"year": 2020, "make": "Toyota", "model": "Camry", "trim": "LE"}
    ).json()
    r = client.post(
        f"/api/vehicles/{v['id']}/manuals/upload",
        files={"file": ("m.pdf", make_pdf(PAGES), "application/pdf")},
        data={"title": "Camry OM"},
    )
    assert r.status_code == 200, r.text
    return v, r.json()


def test_upload_extracts_pages(client):
    _, m = setup_vehicle(client)
    assert m["page_count"] == 3 and m["text_pages"] == 3


def test_vehicle_is_deduplicated(client):
    a = client.post("/api/vehicles", json={"year": 2020, "make": "Toyota", "model": "Camry"}).json()
    b = client.post("/api/vehicles", json={"year": 2020, "make": "toyota", "model": "camry"}).json()
    assert a["id"] == b["id"]


def test_search_finds_exact_code_page(client):
    from app import indexer

    v, _ = setup_vehicle(client)
    hits = indexer.get_index(v["id"]).search("P0301 error code")
    assert hits[0]["page"] == 2 and hits[0]["ref"] == 1


def test_search_no_match_returns_empty(client):
    from app import indexer

    v, _ = setup_vehicle(client)
    assert indexer.get_index(v["id"]).search("zzzqqq") == []


def test_rejects_non_pdf_and_private_url(client):
    v, _ = setup_vehicle(client)
    r = client.post(
        f"/api/vehicles/{v['id']}/manuals/upload", files={"file": ("x.pdf", b"nope", "application/pdf")}
    )
    assert r.status_code == 400
    r = client.post(f"/api/vehicles/{v['id']}/manuals/from-url", json={"url": "http://127.0.0.1:8000/x.pdf"})
    assert r.status_code == 400


def test_pdf_served_and_delete(client):
    _, m = setup_vehicle(client)
    assert client.get(f"/api/manuals/{m['id']}/pdf").content.startswith(b"%PDF")
    client.delete(f"/api/manuals/{m['id']}")
    assert client.get(f"/api/manuals/{m['id']}/pdf").status_code == 404


def test_citation_extraction():
    from app.agent import extract_sources

    manuals = [{"id": "a", "title": "A"}, {"id": "b", "title": "B"}]
    s = extract_sources("See [M2 p.14] and [M1 p.3], again [M2 p.14], bogus [M9 p.1].", manuals)
    assert [(x["manual_id"], x["page"]) for x in s] == [("b", 14), ("a", 3)]


def test_chat_without_api_key_is_503(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    v, _ = setup_vehicle(client)
    r = client.post(f"/api/vehicles/{v['id']}/chat", json={"messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 503


def test_vin_validation(client):
    assert client.post("/api/vehicles/decode-vin", json={"vin": "BAD"}).status_code == 400


def test_models_are_filtered_to_the_exact_make(client, monkeypatch):
    import asyncio

    from app import vehicles

    rows = [
        {"Make_Name": "FORD", "Model_Name": "F-150"},
        {"Make_Name": "BRADFORD BUILT", "Model_Name": "Bradford Built"},
        {"Make_Name": "Ford", "Model_Name": "Focus"},
    ]

    async def fake_get(client, path):
        return rows

    monkeypatch.setattr(vehicles, "_get", fake_get)
    vehicles._cache.clear()
    assert asyncio.run(vehicles.list_models("Ford", 2019)) == ["F-150", "Focus"]


def _mock_downloads(monkeypatch, handler):
    """Route the import endpoint's httpx.Client through a mock transport (no network, no DNS)."""
    import httpx

    from app import main

    real = httpx.Client
    monkeypatch.setattr(
        main.httpx, "Client", lambda *a, **k: real(transport=httpx.MockTransport(handler), **k)
    )


def _import(client, url):
    v, _ = setup_vehicle(client)
    return client.post(f"/api/vehicles/{v['id']}/manuals/from-url", json={"url": url, "title": "t"})


def test_import_300_without_location_is_a_clear_error(client, monkeypatch):
    import httpx

    _mock_downloads(monkeypatch, lambda req: httpx.Response(300))
    r = _import(client, "http://8.8.8.8/m.pdf")
    assert r.status_code == 502 and "redirect target" in r.json()["detail"]


def test_import_blocks_redirect_to_private_address(client, monkeypatch):
    import httpx

    _mock_downloads(
        monkeypatch, lambda req: httpx.Response(302, headers={"location": "http://127.0.0.1:8000/api/makes"})
    )
    r = _import(client, "http://8.8.8.8/m.pdf")
    assert r.status_code == 400 and "non-public" in r.json()["detail"]


def test_import_follows_a_public_redirect_to_a_pdf(client, monkeypatch):
    import httpx

    def handler(req):
        if req.url.host == "8.8.8.8":
            return httpx.Response(302, headers={"location": "http://8.8.4.4/real.pdf"})
        return httpx.Response(200, content=make_pdf(PAGES), headers={"content-type": "application/pdf"})

    _mock_downloads(monkeypatch, handler)
    r = _import(client, "http://8.8.8.8/m.pdf")
    assert r.status_code == 200 and r.json()["page_count"] == 3


def test_import_gives_up_on_a_redirect_loop(client, monkeypatch):
    import httpx

    _mock_downloads(
        monkeypatch, lambda req: httpx.Response(302, headers={"location": "http://8.8.8.8/again"})
    )
    r = _import(client, "http://8.8.8.8/m.pdf")
    assert r.status_code == 400 and "redirects" in r.json()["detail"]


def test_docs_are_reachable_and_carry_real_content(client):
    index = client.get("/docs")
    assert index.status_code == 200 and "ManualMate docs" in index.text and "reset" in index.text
    card = client.get("/docs/PROTOTYPE")
    assert card.status_code == 200
    assert "Falsification" in card.text and "Kill criteria" in card.text  # rendered card, not an empty shell
    assert "<h2>" in card.text  # markdown was actually rendered


def test_docs_reject_unknown_names_and_traversal(client):
    assert client.get("/docs/NOPE").status_code == 404
    assert client.get("/docs/..%2Fjustfile").status_code == 404
    assert client.get("/docs/pyproject").status_code == 404


def test_builtin_api_docs_are_off(client):
    assert client.get("/openapi.json").status_code == 404


def test_cloudbuild_keeps_the_platform_invariants():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    cb = (root / "cloudbuild.yaml").read_text("utf-8")
    docker = (root / "Dockerfile").read_text("utf-8")
    for needle in (
        "gchg-nds-tech-div-prototypes",
        "us-central1",
        "--no-allow-unauthenticated",
        "gchg-prototypes-runtime-sa@",
        "gchg-prototypes-build-sa@",
        "--min-instances=0",
        "CLOUD_LOGGING_ONLY",
    ):
        assert needle in cb, needle
    order = [cb.index(f"id: {step}") for step in ("gate", "verify", "build", "smoke", "push", "deploy")]
    assert order == sorted(order), "pipeline order must be gate, verify, build, smoke, push, deploy"
    assert "--allow-unauthenticated" not in cb.replace("--no-allow-unauthenticated", "")
    # the deployed image must carry every file the docs routes read, and bind the Cloud Run port
    for doc in ("README.md", "PROTOTYPE.md", "STATUS.md"):
        assert doc in docker
    assert "${PORT:-8080}" in docker


def test_filler_words_do_not_outrank_the_topic(client):
    """Regression: 'what should I do if the brake warning light comes on' ranked a page full of
    filler words above the page that actually covers the brake warning light (real Bolt manual)."""
    from app import indexer

    filler = "What should you do if the light comes on? You should check what the guide says. " * 12
    topic = "Brake system warning light. Stop the vehicle safely and call for service."
    v = client.post("/api/vehicles", json={"year": 2027, "make": "Chevrolet", "model": "Bolt"}).json()
    pdf = make_pdf([filler.replace("(", "").replace(")", ""), "Unrelated page about wiper blades.", topic])
    r = client.post(
        f"/api/vehicles/{v['id']}/manuals/upload", files={"file": ("m.pdf", pdf, "application/pdf")}
    )
    assert r.status_code == 200
    hits = indexer.get_index(v["id"]).search("What should I do if the brake warning light comes on?", k=3)
    assert hits[0]["page"] == 3, [(h["page"], h["score"]) for h in hits]


def test_tokenizer_keeps_codes_and_drops_filler():
    from app.indexer import tokenize

    assert tokenize("What does code P0301 mean?") == ["code", "p0301", "mean"]
    assert tokenize("the of a") == ["the", "of", "a"]  # all-filler text falls back to raw tokens


def test_saved_vehicles_are_listed_with_manual_counts(client):
    assert client.get("/api/vehicles").json() == []
    v, _ = setup_vehicle(client)  # Toyota Camry with one manual
    other = client.post("/api/vehicles", json={"year": 2019, "make": "Ford", "model": "F-150"}).json()
    listed = client.get("/api/vehicles").json()
    assert [(x["make"], x["manual_count"]) for x in listed] == [("Ford", 0), ("Toyota", 1)]
    assert {x["id"] for x in listed} == {v["id"], other["id"]}


def test_deleting_a_vehicle_removes_its_manuals_but_not_others(client):
    v, m = setup_vehicle(client)
    keep = client.post("/api/vehicles", json={"year": 2019, "make": "Ford", "model": "F-150"}).json()
    kept_manual = client.post(
        f"/api/vehicles/{keep['id']}/manuals/upload",
        files={"file": ("k.pdf", make_pdf(PAGES), "application/pdf")},
    ).json()
    assert client.delete(f"/api/vehicles/{v['id']}").status_code == 200
    assert client.get(f"/api/vehicles/{v['id']}").status_code == 404
    assert client.get(f"/api/manuals/{m['id']}/pdf").status_code == 404
    assert client.get(f"/api/manuals/{kept_manual['id']}/pdf").status_code == 200
    assert [x["id"] for x in client.get("/api/vehicles").json()] == [keep["id"]]


def test_deleting_an_unknown_vehicle_is_404(client):
    assert client.delete("/api/vehicles/nope").status_code == 404


def test_vehicle_can_be_added_again_after_delete(client):
    v, _ = setup_vehicle(client)
    client.delete(f"/api/vehicles/{v['id']}")
    again = client.post(
        "/api/vehicles", json={"year": 2020, "make": "Toyota", "model": "Camry", "trim": "LE"}
    ).json()
    assert again["id"] != v["id"] and client.get(f"/api/vehicles/{again['id']}/manuals").json() == []
