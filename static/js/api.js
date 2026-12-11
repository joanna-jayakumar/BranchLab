/* BranchLab Frontend API Client (Offline localhost) */

const BranchLabAPI = {
  async request(path, method = "GET", body = null) {
    const opts = { method, headers: {} };
    if (body !== null) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    const resp = await fetch(path, opts);
    const data = await resp.json().catch(() => ({ ok: false, error: `HTTP ${resp.status}` }));
    if (!resp.ok && data.ok !== false) {
      data.ok = false;
      data.error = data.error || `HTTP ${resp.status}`;
    }
    return data;
  },

  async download(path, body, fallbackFilename) {
    const resp = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    });
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({ error: `Download failed (${resp.status})` }));
      throw new Error(err.error || "Download failed");
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = fallbackFilename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
};
