const { useState, useEffect, useRef, useCallback } = React; // vendored UMD globals
const { createRoot } = ReactDOM;

const html = htm.bind(React.createElement);

async function api(path, opts = {}) {
  const res = await fetch("/api" + path, opts);
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch { /* ignore */ }
    throw new Error(detail);
  }
  return res.json();
}
const post = (path, body) =>
  api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

const label = (v) => [v.year, v.make, v.model, v.trim].filter(Boolean).join(" ");
const years = Array.from({ length: new Date().getFullYear() + 2 - 1981 }, (_, i) => new Date().getFullYear() + 1 - i);

function VehicleForm({ onVehicle }) {
  const [tab, setTab] = useState("ymmt");
  const [vin, setVin] = useState("");
  const [year, setYear] = useState("");
  const [make, setMake] = useState("");
  const [model, setModel] = useState("");
  const [trim, setTrim] = useState("");
  const [makes, setMakes] = useState([]);
  const [models, setModels] = useState([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => { api("/makes").then(setMakes).catch((e) => setErr(e.message)); }, []);
  useEffect(() => {
    setModel(""); setModels([]);
    if (make && year) api(`/models?make=${encodeURIComponent(make)}&year=${year}`).then(setModels).catch((e) => setErr(e.message));
  }, [make, year]);

  const submit = async () => {
    setBusy(true); setErr("");
    try {
      const v = tab === "vin"
        ? await post("/vehicles/decode-vin", { vin })
        : await post("/vehicles", { year: Number(year), make, model, trim });
      onVehicle(v);
    } catch (e) { setErr(e.message); } finally { setBusy(false); }
  };
  const ready = tab === "vin" ? vin.trim().length === 17 : year && make && model;

  return html`<div>
    <h2>Your vehicle</h2>
    <div className="tabs">
      <button className=${tab === "ymmt" ? "on" : ""} onClick=${() => setTab("ymmt")}>Year / Make / Model</button>
      <button className=${tab === "vin" ? "on" : ""} onClick=${() => setTab("vin")}>VIN</button>
    </div>
    ${tab === "vin" ? html`
      <label>17-character VIN</label>
      <input value=${vin} maxLength=${17} placeholder="1HGCM82633A004352" onInput=${(e) => setVin(e.target.value.toUpperCase())} />
    ` : html`
      <div className="row">
        <div><label>Year</label>
          <select value=${year} onChange=${(e) => setYear(e.target.value)}>
            <option value="">Select</option>${years.map((y) => html`<option key=${y} value=${y}>${y}</option>`)}
          </select></div>
        <div><label>Make</label>
          <select value=${make} onChange=${(e) => setMake(e.target.value)}>
            <option value="">Select</option>${makes.map((m) => html`<option key=${m} value=${m}>${m}</option>`)}
          </select></div>
      </div>
      <label>Model</label>
      <${ModelInput} models=${models} value=${model} onChange=${setModel} />
      <label>Trim (optional)</label>
      <input value=${trim} placeholder="e.g. EX-L, XLT, Limited" onInput=${(e) => setTrim(e.target.value)} />
    `}
    <div style=${{ marginTop: 10 }}><button disabled=${!ready || busy} onClick=${submit}>${busy ? "Looking up…" : "Load manuals"}</button></div>
    ${err && html`<div className="err">${err}</div>`}
  </div>`;
}

function ModelInput({ models, value, onChange }) {
  return html`<div>
    <input list="models" value=${value} placeholder="Select or type a model" onInput=${(e) => onChange(e.target.value)} />
    <datalist id="models">${models.map((m) => html`<option key=${m} value=${m} />`)}</datalist>
  </div>`;
}

function Manuals({ vehicle, manuals, activeId, onSelect, onChanged }) {
  const [cands, setCands] = useState([]);
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const fileRef = useRef();

  useEffect(() => { api(`/vehicles/${vehicle.id}/candidates`).then(setCands).catch(() => setCands([])); }, [vehicle.id]);

  const run = async (fn) => {
    setBusy(true); setErr("");
    try { const m = await fn(); await onChanged(m?.id); } catch (e) { setErr(e.message); } finally { setBusy(false); }
  };
  const upload = (file) => run(() => {
    const fd = new FormData(); fd.append("file", file); fd.append("title", file.name.replace(/\.pdf$/i, ""));
    return api(`/vehicles/${vehicle.id}/manuals/upload`, { method: "POST", body: fd });
  });
  const fromUrl = () => run(async () => { const m = await post(`/vehicles/${vehicle.id}/manuals/from-url`, { url }); setUrl(""); return m; });
  const remove = (id) => run(() => api(`/manuals/${id}`, { method: "DELETE" }));

  return html`<div>
    <h2>Manuals</h2>
    ${manuals.length === 0 && html`<div className="hint">No manuals yet. Find your manual below, then add the PDF.</div>`}
    ${manuals.map((m, i) => html`<div key=${m.id} className=${"item" + (m.id === activeId ? " on" : "")}>
      <div className="t" onClick=${() => onSelect(m.id)}>M${i + 1}: ${m.title}<small>${m.page_count} pages${m.text_pages < m.page_count * 0.5 ? " · little extractable text (scanned?)" : ""}</small></div>
      <button className="danger" title="Remove" disabled=${busy} onClick=${() => remove(m.id)}>✕</button>
    </div>`)}

    <h2>Find a manual</h2>
    ${cands.map((c) => html`<div key=${c.url} className="item"><div className="t"><a href=${c.url} target="_blank" rel="noreferrer">${c.title}</a><small>${c.source}</small></div></div>`)}
    <div className="hint">Official portal links may change. Download the PDF, then add it here.</div>

    <h2>Add a manual</h2>
    <input type="file" accept="application/pdf" ref=${fileRef} style=${{ display: "none" }} onChange=${(e) => e.target.files[0] && upload(e.target.files[0])} />
    <button disabled=${busy} onClick=${() => fileRef.current.click()}>Upload PDF</button>
    <label>…or import from a direct PDF link</label>
    <div className="row"><input value=${url} placeholder="https://…/owners-manual.pdf" onInput=${(e) => setUrl(e.target.value)} />
      <button style=${{ flex: "0 0 auto" }} disabled=${busy || !url} onClick=${fromUrl}>Import</button></div>
    ${busy && html`<div className="hint">Working… large manuals can take a minute to index.</div>`}
    ${err && html`<div className="err">${err}</div>`}
  </div>`;
}

function Viewer({ manual, page, nonce, onJump }) {
  const [value, setValue] = useState("");
  useEffect(() => { setValue(String(page)); }, [page, manual?.id]);
  if (!manual) return html`<div className="empty">Add or select a manual to read it here.<br />Answers in the chat link to the exact page.</div>`;
  const go = () => {
    const n = Math.round(Number(value));
    if (Number.isFinite(n) && n >= 1 && n <= manual.page_count) onJump(manual.id, n);
    else setValue(String(page));
  };
  return html`<${React.Fragment}>
    <div className="viewbar">
      <label htmlFor="gopage">Go to page</label>
      <input id="gopage" type="number" min="1" max=${manual.page_count} value=${value}
        onInput=${(e) => setValue(e.target.value)} onKeyDown=${(e) => { if (e.key === "Enter") go(); }} />
      <span>of ${manual.page_count}</span>
      <button onClick=${go}>Go</button>
    </div>
    <iframe key=${manual.id + ":" + page + ":" + nonce} title=${manual.title} src=${`/api/manuals/${manual.id}/pdf#page=${page}`} />
  <//>`;
}

const CITE = /\[M(\d+)\s*p\.?\s*(\d+)\]/g;

function Message({ msg, manuals, onCite }) {
  if (msg.role === "user") return html`<div className="msg user">${msg.content}</div>`;
  const parts = [];
  let last = 0, m;
  CITE.lastIndex = 0;
  while ((m = CITE.exec(msg.content))) {
    parts.push(msg.content.slice(last, m.index));
    const manual = manuals[Number(m[1]) - 1], page = Number(m[2]);
    parts.push(manual
      ? html`<button key=${m.index} className="cite" style=${{ cursor: "pointer", border: 0 }} title=${manual.title} onClick=${() => onCite(manual.id, page)}>M${m[1]} p.${page}</button>`
      : m[0]);
    last = m.index + m[0].length;
  }
  parts.push(msg.content.slice(last));
  return html`<div className=${"msg assistant" + (msg.error ? " err" : "")}>${parts}</div>`;
}

const SUGGESTIONS = ["What does the check engine light mean?", "How do I reset the tire pressure monitor?", "What does error code P0301 mean?", "How do I jump-start the car?"];

function Chat({ vehicle, manuals, onCite }) {
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const endRef = useRef();
  useEffect(() => { setMsgs([]); }, [vehicle.id]);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy]);

  const send = async (q) => {
    const content = (q ?? text).trim();
    if (!content || busy) return;
    const next = [...msgs, { role: "user", content }];
    setMsgs(next); setText(""); setBusy(true);
    try {
      const r = await post(`/vehicles/${vehicle.id}/chat`, { messages: next.map(({ role, content }) => ({ role, content })) });
      setMsgs([...next, { role: "assistant", content: r.answer }]);
    } catch (e) {
      setMsgs([...next, { role: "assistant", content: "Error: " + e.message, error: true }]);
    } finally { setBusy(false); }
  };

  return html`<div className="panel chat">
    <div className="msgs">
      ${msgs.length === 0 && html`<div>
        <div className="hint">${manuals.length ? "Ask how to do something, or what a warning light or error code means." : "Add a manual for grounded answers. Without one, the assistant can only give general guidance."}</div>
        <div className="chips">${SUGGESTIONS.map((s) => html`<button key=${s} onClick=${() => send(s)}>${s}</button>`)}</div>
      </div>`}
      ${msgs.map((m, i) => html`<${Message} key=${i} msg=${m} manuals=${manuals} onCite=${onCite} />`)}
      ${busy && html`<div className="hint">Searching the manual…</div>`}
      <div ref=${endRef} />
    </div>
    <div className="compose">
      <textarea value=${text} placeholder="Ask about your vehicle…" onInput=${(e) => setText(e.target.value)}
        onKeyDown=${(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }} />
      <button disabled=${busy || !text.trim()} onClick=${() => send()}>Send</button>
    </div>
  </div>`;
}

function SavedCars({ onPick }) {
  const [cars, setCars] = useState(null);
  const [err, setErr] = useState("");
  const load = useCallback(() => api("/vehicles").then(setCars).catch((e) => { setErr(e.message); setCars([]); }), []);
  useEffect(() => { load(); }, [load]);
  const remove = async (c) => {
    const n = c.manual_count;
    if (!window.confirm(`Delete ${label(c)}${n ? ` and its ${n} manual${n === 1 ? "" : "s"}` : ""}? This cannot be undone.`)) return;
    try { await api(`/vehicles/${c.id}`, { method: "DELETE" }); await load(); } catch (e) { setErr(e.message); }
  };
  if (!cars || cars.length === 0) return err ? html`<div className="err">${err}</div>` : null;
  return html`<div>
    <h2>My cars</h2>
    ${cars.map((c) => html`<div key=${c.id} className="item">
      <div className="t" onClick=${() => onPick(c)}>${label(c)}<small>${c.vin ? c.vin + " · " : ""}${c.manual_count} manual${c.manual_count === 1 ? "" : "s"}</small></div>
      <button className="danger" title="Delete this car and its manuals" onClick=${() => remove(c)}>✕</button>
    </div>`)}
    ${err && html`<div className="err">${err}</div>`}
    <div className="hint">Pick a car to open its manuals, or add another below.</div>
  </div>`;
}

function App() {
  const [vehicle, setVehicle] = useState(null);
  const [manuals, setManuals] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [page, setPage] = useState(1);
  const [nonce, setNonce] = useState(0);

  const refresh = useCallback(async (v, selectId) => {
    const list = await api(`/vehicles/${v.id}/manuals`);
    setManuals(list);
    setActiveId((cur) => selectId || (list.some((m) => m.id === cur) ? cur : list[0]?.id ?? null));
    if (selectId) setPage(1);
  }, []);

  useEffect(() => {
    const id = localStorage.getItem("vehicleId");
    if (id) api(`/vehicles/${id}`).then((v) => { setVehicle(v); return refresh(v); }).catch(() => localStorage.removeItem("vehicleId"));
  }, [refresh]);

  const pick = (v) => { localStorage.setItem("vehicleId", v.id); setVehicle(v); setActiveId(null); refresh(v); };
  const reset = () => { localStorage.removeItem("vehicleId"); setVehicle(null); setManuals([]); setActiveId(null); };
  const cite = (id, p) => { setActiveId(id); setPage(p); setNonce((n) => n + 1); };
  const active = manuals.find((m) => m.id === activeId);

  return html`<div>
    <header><h1>ManualMate</h1><a href="/docs" target="_blank" style=${{ color: "#9db8ff" }}>Docs</a>
      ${vehicle && html`<span className="veh">${label(vehicle)}${vehicle.vin ? " · " + vehicle.vin : ""}</span>
      <button className="ghost" style=${{ color: "#fff" }} onClick=${reset}>My cars</button>`}
    </header>
    <div className="layout">
      <div className="panel">
        ${vehicle
          ? html`<${Manuals} vehicle=${vehicle} manuals=${manuals} activeId=${activeId} onSelect=${(id) => cite(id, 1)} onChanged=${(id) => refresh(vehicle, id)} />`
          : html`<div><${SavedCars} onPick=${pick} /><${VehicleForm} onVehicle=${pick} /></div>`}
      </div>
      <div className="panel viewer"><${Viewer} manual=${active} page=${page} nonce=${nonce} onJump=${cite} /></div>
      ${vehicle ? html`<${Chat} vehicle=${vehicle} manuals=${manuals} onCite=${cite} />`
        : html`<div className="panel"><div className="hint">Enter your vehicle (or VIN) to load its owner's manual, then ask questions about it.</div></div>`}
    </div>
  </div>`;
}

createRoot(document.getElementById("root")).render(html`<${App} />`);
