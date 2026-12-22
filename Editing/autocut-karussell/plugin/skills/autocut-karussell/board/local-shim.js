// Stand-in for the Claude artifact runtime when the board runs on this computer (serve.py).
// db: edits saved to ~/autocut-karussell/edits.json through serve.py. assets: uploads saved to ~/autocut-karussell/uploads/.
// Everything else resolves null, so the board falls back to plain browser downloads for export.
(() => {
  let store = null;
  const listeners = {};
  const ready = fetch("/_db").then(r => { if (!r.ok) throw new Error("db " + r.status); return r.json(); }).then(j => { store = j || {}; });
  const doc = (id, v) => ({ id, data: () => v, metadata: {} });
  const snap = changes => ({ metadata: { fromCache: false }, docChanges: () => changes, docs: changes.map(c => c.doc), empty: !changes.length });
  const emit = (col, changes) => (listeners[col] || []).forEach(cb => { try { cb(snap(changes)); } catch (e) { console.error(e); } });
  const req = async (method, path, body) => {
    const r = await fetch(path, { method, body, headers: body ? { "Content-Type": "application/json" } : {} });
    if (!r.ok) throw { code: "unavailable", message: "local board server said " + r.status };
    return r;
  };
  const db = {
    collection: col => ({
      onSnapshot(cb, err) {
        (listeners[col] = listeners[col] || []).push(cb);
        ready.then(() => cb(snap(Object.entries(store[col] || {}).map(([id, v]) => ({ type: "added", doc: doc(id, v) })))))
          .catch(() => err && err({ code: "unavailable" }));
        return () => { listeners[col] = (listeners[col] || []).filter(f => f !== cb); };
      },
    }),
    doc: path => {
      const [col, id] = path.split("/");
      const url = "/_db/" + encodeURIComponent(col) + "/" + encodeURIComponent(id);
      return {
        async get() { await ready; const v = (store[col] || {})[id]; return { id, exists: v !== undefined, data: () => v }; },
        async set(v) {
          const clean = JSON.parse(JSON.stringify(v));
          await req("PUT", url, JSON.stringify(clean)); await ready;
          const had = (store[col] = store[col] || {})[id] !== undefined; store[col][id] = clean;
          emit(col, [{ type: had ? "modified" : "added", doc: doc(id, clean) }]);
        },
        async delete() {
          await req("DELETE", url); await ready;
          const v = (store[col] || {})[id]; if (store[col]) delete store[col][id];
          emit(col, [{ type: "removed", doc: doc(id, v) }]);
        },
      };
    },
  };
  const assets = {
    async upload(blob) {
      const r = await fetch("/_upload", { method: "POST", body: blob, headers: { "Content-Type": blob.type || "application/octet-stream" } });
      if (!r.ok) throw { code: r.status === 413 ? "too_large" : "unavailable" };
      return r.json();
    },
  };
  window.claude = { use: async name => (name === "db" ? db : name === "assets" ? assets : null) };
})();
