// My Account, People management, Subs Web Address, and full Notifications (Email + Apprise).
import { send } from "./net.js";
import { attachPasswordMeter } from "./pwmeter.js";

const byId = (id) => document.getElementById(id);
const EVENTS = [
  ["ready", "Subtitles or lyrics finished", false],
  ["failed", "A subtitle or lyrics job failed", false],
  ["finished", "The queue finished", false],
  ["quality", "Subtitles scored low confidence (Poor)", false],
  ["connection", "A media server connection stopped working", true],
];
const ROLE = { user: "User", admin: "Admin", super: "Super admin" };
let me = null;

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "text") node.textContent = v;
    else if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== false && v !== null && v !== undefined) node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}

const isAdmin = () => !!me && me.role !== "user";
const isSuper = () => !!me && me.role === "super";

async function run(statusId, button, work) {
  const note = byId(statusId);
  if (note) { note.textContent = ""; note.classList.remove("error-text"); }
  if (button) button.disabled = true;
  try {
    const said = await work();
    if (note) note.textContent = said || "";
  } catch (e) {
    if (e.status === 401) { location.href = "/signin"; return; }
    if (note) { note.textContent = e.message; note.classList.add("error-text"); }
  } finally {
    if (button) button.disabled = false;
  }
}

function onForm(formId, statusId, work) {
  const f = byId(formId);
  if (!f) return;
  f.addEventListener("submit", (e) => {
    e.preventDefault();
    run(statusId, e.submitter, work);
  });
}

function ask(title, text, goLabel) {
  const dialog = byId("account-ask");
  byId("account-ask-h").textContent = title;
  byId("account-ask-text").textContent = text;
  byId("account-ask-go").textContent = goLabel;
  dialog.returnValue = "";
  dialog.showModal();
  return new Promise((resolve) => {
    dialog.addEventListener("close", () => resolve(dialog.returnValue === "go"), { once: true });
  });
}

function showOnce(title, text, secret) {
  byId("secret-h").textContent = title;
  byId("secret-text").textContent = text;
  byId("secret-value").textContent = secret;
  byId("secret-copied").textContent = "";
  byId("secret-dialog").showModal();
}

async function copySecret() {
  try {
    await navigator.clipboard.writeText(byId("secret-value").textContent);
    byId("secret-copied").textContent = "Copied.";
  } catch {
    byId("secret-copied").textContent = "Copying is not available here. Select the text and copy it.";
  }
}

function applyRoleVisibility() {
  document.body.classList.toggle("is-user", !isAdmin());
  for (const node of document.querySelectorAll("[data-super]")) node.disabled = !isSuper();
  for (const node of document.querySelectorAll(".super-note")) node.hidden = isSuper();
}

// ---------- My Account ----------
function showMe() {
  if (!me) return;
  applyRoleVisibility();
  const who = byId("who-name");
  if (who) who.textContent = me.name;
  byId("me-who").textContent = "Username: " + me.username + " (" + (ROLE[me.role] || me.role) + ")";
  byId("me-name").value = me.name;
  byId("me-email").value = me.email || "";
  byId("me-profile-password").value = "";
  byId("me-events").replaceChildren(...EVENTS.filter(([, , admins]) => isAdmin() || !admins)
    .map(([key, label]) => {
      const box = el("input", { type: "checkbox", value: key });
      box.checked = (me.events || []).includes(key);
      return el("label", { class: "check" }, box, el("span", { text: label }));
    }));
  byId("me-alert-note").textContent = me.email ? "Alerts are sent to your email."
    : me.has_message_address ? "Alerts are sent to the message address an admin saved for you."
      : "Add your email above to receive personal alerts.";
  byId("me-codes-state").textContent = me.totp_on
    ? "Two-step codes are on. Signing in asks for a 6-digit code from your authenticator app."
    : "Two-step codes are off." + (isAdmin() ? " They are recommended for admins." : "");
  byId("me-codes-off").hidden = !me.totp_on;
  byId("me-codes-new").hidden = !me.totp_on;
  byId("me-codes-start").hidden = me.totp_on;
  byId("me-codes-password").value = "";
}

async function loadMe() {
  me = await send("GET", "/api/me");
  showMe();
}

function endSetup() {
  byId("me-codes-setup").hidden = true;
  byId("me-codes-qr").removeAttribute("src");
  byId("me-codes-key").textContent = "";
  byId("me-codes-value").value = "";
}

function showBackup(codes) {
  showOnce("Save Your Backup Codes",
    "Each code works once if you do not have your phone. Keep them somewhere safe. They are not shown again.",
    codes.join("\n"));
}

function wireAccount() {
  onForm("me-profile", "me-profile-status", async () => {
    const events = [...byId("me-events").querySelectorAll("input:checked")].map((b) => b.value);
    me = await send("PUT", "/api/me", {
      name: byId("me-name").value, email: byId("me-email").value, events,
      password: byId("me-profile-password").value,
    });
    showMe();
    return "Saved.";
  });
  const refreshMeMeter = attachPasswordMeter("me-new", "me-pw-meter", () => (me && me.username) || "");
  onForm("me-password-form", "me-password-status", async () => {
    if (byId("me-new").value !== byId("me-again").value) throw new Error("The two new passwords do not match.");
    await send("POST", "/api/me/password", { current: byId("me-current").value, new: byId("me-new").value });
    byId("me-password-form").reset();
    refreshMeMeter();
    return "Your password is changed. Other devices are signed out.";
  });
  byId("me-codes-start").addEventListener("click", (e) => run("me-codes-status", e.target, async () => {
    const found = await send("POST", "/api/me/codes/start", { password: byId("me-codes-password").value });
    byId("me-codes-qr").src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(found.qr);
    byId("me-codes-key").textContent = found.secret.replace(/(.{4})/g, "$1 ").trim();
    byId("me-codes-setup").hidden = false;
    byId("me-codes-value").focus();
    return "";
  }));
  onForm("me-codes-confirm", "me-codes-status", async () => {
    const r = await send("POST", "/api/me/codes/confirm", { code: byId("me-codes-value").value });
    endSetup();
    await loadMe();
    showBackup(r.backup);
    return "Two-step codes are on.";
  });
  byId("me-codes-new").addEventListener("click", (e) => run("me-codes-status", e.target, async () => {
    const r = await send("POST", "/api/me/codes/backup", { password: byId("me-codes-password").value });
    byId("me-codes-password").value = "";
    showBackup(r.backup);
    return "New backup codes made. The old ones no longer work.";
  }));
  byId("me-codes-off").addEventListener("click", (e) => run("me-codes-status", e.target, async () => {
    await send("POST", "/api/me/codes/off", { password: byId("me-codes-password").value });
    await loadMe();
    return "Two-step codes are off.";
  }));
  byId("me-sign-out").addEventListener("click", (e) => run("me-devices-status", e.target, async () => {
    await send("POST", "/api/auth/sign-out");
    location.href = "/signin";
    return "";
  }));
  byId("me-sign-out-others").addEventListener("click", (e) => run("me-devices-status", e.target, async () => {
    await send("POST", "/api/me/sign-out-others");
    return "Your other devices are signed out.";
  }));
}

// ---------- People (admins) ----------
function handedOver(r, what) {
  if (r.sent) return what + " A temporary password was sent to " + r.person.name + ".";
  showOnce("Temporary Password for " + r.person.name,
    (r.why ? "It could not be sent: " + r.why + " " : "")
    + "Give it to them yourself. It lasts 72 hours and is not shown again. Username: " + r.person.username,
    r.password);
  return what;
}

function field(label, input) {
  const id = "f-" + Math.random().toString(36).slice(2, 10);
  input.id = id;
  return el("div", { class: "field" }, el("label", { for: id, text: label }), input);
}

function tick(label) {
  const box = el("input", { type: "checkbox" });
  return [box, el("label", { class: "check" }, box, el("span", { text: label }))];
}

function personStatus(p) {
  const parts = [ROLE[p.role] || p.role, p.username];
  if (!p.enabled) parts.push("Turned off");
  else if (p.must_change) parts.push("Waiting for first sign-in");
  if (p.totp_on) parts.push("Two-step codes on");
  parts.push(p.last_sign_in ? "Last signed in " + new Date(p.last_sign_in * 1000).toLocaleString() : "Never signed in");
  return parts.join(" · ");
}

function personCard(p) {
  const self = p.id === me.id;
  const card = el("details", { class: "person" },
    el("summary", {}, el("span", { class: "person-name", text: p.name }),
      el("span", { class: "field-note", text: personStatus(p) })));
  if (p.role === "super" && !self) {
    card.append(el("p", { class: "field-note", text: "Only the super admin can change this account." }));
    return card;
  }
  const name = el("input", { type: "text", maxlength: "60" }); name.value = p.name;
  const email = el("input", { type: "email", autocomplete: "off" }); email.value = p.email;
  const role = el("select", {}, el("option", { value: "user", text: "User" }), el("option", { value: "admin", text: "Admin" }));
  role.value = p.role === "admin" ? "admin" : "user";
  const [enabled, enabledRow] = tick("This account can sign in"); enabled.checked = p.enabled;
  const message = el("input", { type: "password", autocomplete: "new-password" });
  const [dropMessage, dropRow] = tick("Remove the saved message address");
  const mine = el("input", { type: "password", autocomplete: "current-password" });
  const status = el("p", { class: "field-note", role: "status" });
  const say = async (button, work) => {
    status.textContent = ""; status.classList.remove("error-text"); button.disabled = true;
    try { await work(); } catch (e) { status.textContent = e.message; status.classList.add("error-text"); }
    finally { button.disabled = false; }
  };
  const save = el("button", { type: "submit", class: "primary", text: "Save" });
  const form = el("form", { class: "connection", novalidate: true },
    field("Name", name), field("Email", email),
    self ? null : field("Role", role), self ? null : enabledRow,
    field(p.message_kind ? "Message address (a " + p.message_kind + " address is saved; leave empty to keep)" : "Message address (optional, for Discord/ntfy/etc.)", message),
    p.message_kind ? dropRow : null,
    self ? field("Your current password (only needed to change your email or message address)", mine) : null,
    el("div", { class: "job-actions" }, save));
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    say(save, async () => {
      await send("PUT", "/api/people/" + p.id, {
        name: name.value, email: email.value,
        role: self ? p.role : role.value, enabled: self ? true : enabled.checked,
        message_address: dropMessage.checked ? "" : (message.value.trim() || null),
        password: mine.value,
      });
      if (self) await loadMe();
      await loadPeople("Saved " + name.value + ".");
    });
  });
  card.append(form);
  if (!self) {
    const [show, showRow] = tick("Show me the temporary password instead of sending it");
    const [drop, dropCodesRow] = tick("Also turn off their two-step codes");
    const reset = el("button", { type: "button", class: "secondary", text: "Reset Password" });
    const remove = el("button", { type: "button", class: "quiet", text: "Remove" });
    reset.addEventListener("click", () => say(reset, async () => {
      if (!await ask("Reset password for " + p.name + "?", "They will be signed out everywhere and get a temporary password.", "Reset Password")) return;
      const r = await send("POST", "/api/people/" + p.id + "/reset", { show: show.checked, drop_codes: drop.checked });
      await loadPeople(handedOver(r, "Password reset."));
    }));
    remove.addEventListener("click", () => say(remove, async () => {
      if (!await ask("Remove " + p.name + "?", "They can no longer sign in.", "Remove")) return;
      await send("DELETE", "/api/people/" + p.id);
      await loadPeople("Removed " + p.name + ".");
    }));
    card.append(el("div", { class: "connection" }, showRow, p.totp_on ? dropCodesRow : null, el("div", { class: "job-actions" }, reset, remove)));
  }
  card.append(status);
  return card;
}

async function loadPeople(said) {
  const found = await send("GET", "/api/people");
  const list = byId("people-list");
  const open = new Set([...list.querySelectorAll("details[open]")].map((d) => d.dataset.id));
  list.replaceChildren(...found.people.map((p) => {
    const card = personCard(p);
    card.dataset.id = String(p.id);
    card.open = open.has(String(p.id));
    return card;
  }));
  byId("people-status").textContent = said || "";
}

// ---------- Notifications (admins) ----------
function recipientCard(rec) {
  const isNew = !rec.id;
  const box = el("details", { class: "person" });
  if (isNew) box.open = true;
  const title = rec.name || "New person or service";
  const sub = rec.kind === "service"
    ? (rec.service_label ? rec.service_label + " service" : "Service") + (rec.enabled ? "" : " · Off")
    : (rec.email || "Email") + (rec.enabled ? "" : " · Off");
  box.append(el("summary", {}, el("span", { class: "person-name", text: title }), el("span", { class: "field-note", text: sub })));

  const name = el("input", { type: "text", maxlength: "60" }); name.value = rec.name || "";
  const kind = el("select", {}, el("option", { value: "email", text: "Email" }), el("option", { value: "service", text: "Messaging service (Discord, ntfy, Telegram, etc.)" }));
  kind.value = rec.kind || "email";
  const addr = el("input", { type: kind.value === "service" ? "password" : "text", autocomplete: "new-password" });
  addr.value = kind.value === "email" ? (rec.email || "") : "";
  addr.placeholder = kind.value === "service"
    ? (rec.service_label ? "Saved (" + rec.service_label + ") — leave empty to keep" : "e.g. ntfys://ntfy.sh/my-topic or discord://...")
    : "name@example.com";
  kind.addEventListener("change", () => {
    addr.type = kind.value === "service" ? "password" : "text";
    addr.placeholder = kind.value === "service" ? "e.g. ntfys://ntfy.sh/my-topic or discord://..." : "name@example.com";
  });
  const [enabled, enabledRow] = tick("Enabled"); enabled.checked = rec.enabled !== false;
  const evBoxes = EVENTS.map(([key, label]) => {
    const [cb, row] = tick(label);
    cb.checked = (rec.events || ["ready", "failed"]).includes(key);
    cb.value = key;
    return [cb, row];
  });
  const status = el("p", { class: "field-note", role: "status", text: rec.last_result || "" });
  const say = async (btn, fn) => {
    status.textContent = ""; status.classList.remove("error-text"); btn.disabled = true;
    try { status.textContent = (await fn()) || ""; }
    catch (e) { status.textContent = e.message; status.classList.add("error-text"); }
    finally { btn.disabled = false; }
  };
  const saveBtn = el("button", { type: "submit", class: "primary", text: "Save" });
  const testBtn = el("button", { type: "button", class: "secondary", text: "Send Test" });
  const delBtn = el("button", { type: "button", class: "quiet", text: "Remove" });
  if (isNew) testBtn.hidden = true;
  testBtn.addEventListener("click", () => say(testBtn, async () => (await send("POST", "/api/notify/recipients/" + rec.id + "/test", {})).message));
  delBtn.addEventListener("click", () => say(delBtn, async () => {
    if (isNew) { box.remove(); return ""; }
    renderNotify(await send("DELETE", "/api/notify/recipients/" + rec.id));
    return "";
  }));
  const form = el("form", { class: "connection", novalidate: true },
    field("Name", name), field("Type", kind), field("Address", addr), enabledRow,
    el("div", { class: "notify-events" }, ...evBoxes.map(([, r]) => r)),
    el("div", { class: "job-actions" }, saveBtn, testBtn, delBtn));
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    say(saveBtn, async () => {
      const events = evBoxes.filter(([cb]) => cb.checked).map(([cb]) => cb.value);
      const res = await send("POST", "/api/notify/recipients", {
        id: rec.id || "", name: name.value, kind: kind.value, address: addr.value,
        enabled: enabled.checked, events,
      });
      renderNotify(res);
      return "Saved.";
    });
  });
  box.append(form, status);
  return box;
}

function renderNotify(data) {
  const email = data.email || {};
  byId("mail-host").value = email.host || "smtp.gmail.com";
  byId("mail-port").value = email.port || 587;
  byId("mail-user").value = email.username || "";
  byId("mail-password").value = "";
  byId("mail-password").placeholder = email.has_password ? "Saved (leave empty to keep)" : "App password";
  byId("mail-from").value = email.from || "";
  byId("notify-list").replaceChildren(...(data.recipients || []).map(recipientCard));
}

async function loadNotify() {
  renderNotify(await send("GET", "/api/notify"));
}

function wireAdmin() {
  onForm("people-add", "people-add-status", async () => {
    const r = await send("POST", "/api/people", {
      username: byId("new-username").value, name: byId("new-name").value, role: byId("new-role").value,
      email: byId("new-email").value, message_address: byId("new-message").value,
      show: byId("new-show").checked,
    });
    byId("people-add").reset();
    const said = handedOver(r, "Added " + r.person.name + ".");
    await loadPeople();
    return said;
  });
  onForm("address-form", "address-status", async () => {
    const r = await send("PUT", "/api/address", { address: byId("address-value").value });
    byId("address-value").value = r.address;
    return r.address ? "Saved." : "Removed. Password links are off.";
  });
  onForm("mail-form", "mail-status", async () => {
    const res = await send("PUT", "/api/notify/email", {
      host: byId("mail-host").value, port: Number(byId("mail-port").value) || 587,
      username: byId("mail-user").value, password: byId("mail-password").value,
      from: byId("mail-from").value,
    });
    renderNotify(res);
    return "Email settings saved.";
  });
  byId("mail-test").addEventListener("click", (e) => run("mail-status", e.target, async () => {
    return (await send("POST", "/api/notify/email/test", {})).message;
  }));
  byId("notify-add").addEventListener("click", () => {
    byId("notify-list").append(recipientCard({ name: "", kind: "email", enabled: true, events: ["ready", "failed", "finished"] }));
  });
}

async function loadAdmin() {
  if (!isAdmin()) return;
  await Promise.all([
    run("people-status", null, async () => {
      await loadPeople();
      byId("address-value").value = (await send("GET", "/api/address")).address;
      return "";
    }),
    loadNotify().catch((e) => { byId("mail-status").textContent = e.message; }),
  ]);
}

// ---------- Startup ----------
async function start() {
  if (!byId("me-profile")) return;
  wireAccount();
  wireAdmin();
  byId("secret-copy").addEventListener("click", copySecret);
  byId("secret-dialog").addEventListener("close", () => { byId("secret-value").textContent = ""; });
  try {
    const st = await send("GET", "/api/auth/state");
    if (st.setup_needed || !st.signed_in || st.must_change) {
      location.replace("/signin");
      return;
    }
    me = st.user;
    showMe();
  } catch {
    return;
  }
  const acct = byId("account");
  const sett = byId("settings");
  if (acct) {
    new MutationObserver(() => {
      if (!acct.hidden) { endSetup(); loadMe().catch(() => {}); }
    }).observe(acct, { attributes: true, attributeFilter: ["hidden"] });
  }
  if (sett) {
    new MutationObserver(() => {
      if (!sett.hidden && isAdmin()) loadAdmin();
    }).observe(sett, { attributes: true, attributeFilter: ["hidden"] });
    if (!sett.hidden && isAdmin()) loadAdmin();
  }
}

start();
