// Small shared fetch helper for signin.js and account.js.
export async function send(method, path, body) {
  const opts = { method, credentials: "same-origin", headers: {} };
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const r = await fetch(path, opts);
  let data = null;
  try { data = await r.json(); } catch { /* empty */ }
  if (!r.ok) {
    const msg = (data && typeof data.detail === "string") ? data.detail : "Request failed.";
    const err = new Error(msg);
    err.status = r.status;
    err.reason = data && data.reason;
    throw err;
  }
  return data;
}
