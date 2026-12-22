// Sender's dashboard: encrypt, upload, and watch links live.
import { api, csrf, el, humanSize, timeLeft } from "./common.js";
import { fileKey, fromBase64, fromUrlKey, newLinkKey, open, seal, toBase64, toUrlKey } from "./crypto.js";

const form = document.getElementById("send-form");
const input = document.getElementById("file");
const button = form.querySelector('button[type="submit"]');
const progress = form.querySelector("progress");
const status = document.getElementById("send-status");
const result = document.getElementById("result");
const linkBox = document.getElementById("link");
const list = document.getElementById("links");
const feed = document.getElementById("live");
const STORE = `vaultx:keys:${form.dataset.user}`; // link keys remembered on this device only
const POLL_MS = 3000;

const keys = () => { try { return JSON.parse(localStorage.getItem(STORE)) || {}; } catch { return {}; } };
const remember = (id, value) => {
  const all = keys();
  if (value) all[id] = value; else delete all[id];
  localStorage.setItem(STORE, JSON.stringify(all));
};
const linkFor = (id, key) => `${location.origin}/s/${id}#${key}`;

async function copy(text, control) {
  try { await navigator.clipboard.writeText(text); control.textContent = "Copied"; }
  catch { control.textContent = "Copy failed"; }
  setTimeout(() => { control.textContent = "Copy link"; }, 1500);
}

const say = (text, failed = false) => {
  status.textContent = text;
  status.classList.toggle("bad", failed);
};

function upload(body) {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", "/api/shares");
    request.setRequestHeader("Accept", "application/json");
    request.setRequestHeader("X-CSRFToken", csrf());
    request.upload.addEventListener("progress", (e) => {
      if (e.lengthComputable) progress.value = Math.round((e.loaded / e.total) * 100);
    });
    request.addEventListener("load", () => {
      let reply = {};
      try { reply = JSON.parse(request.responseText); } catch { /* non-JSON */ }
      if (request.status === 201) resolve(reply);
      else reject(new Error(reply.error || "Upload failed. Try again."));
    });
    request.addEventListener("error", () => reject(new Error("Connection lost. Try again.")));
    request.send(body);
  });
}

input.addEventListener("change", () => {
  const file = input.files[0];
  document.getElementById("chosen").textContent = file ? `${file.name} · ${humanSize(file.size)}` : "";
});
["dragenter", "dragover"].forEach((type) => form.addEventListener(type, (e) => { e.preventDefault(); form.classList.add("over"); }));
["dragleave", "drop"].forEach((type) => form.addEventListener(type, () => form.classList.remove("over")));
form.addEventListener("drop", (e) => {
  e.preventDefault();
  if (e.dataTransfer.files.length !== 1) return say("Drop one file at a time.", true);
  input.files = e.dataTransfer.files;
  input.dispatchEvent(new Event("change"));
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = input.files[0];
  const passphrase = document.getElementById("passphrase").value;
  if (!file) return say("Choose a file first.", true);
  if (file.size === 0) return say("That file is empty.", true);
  if (file.size > Number(form.dataset.max)) return say("That file is larger than the limit.", true);
  if (passphrase && passphrase.length < 6) return say("Use at least 6 characters for the passphrase.", true);
  if (!window.isSecureContext) return say("Encryption needs HTTPS (or 127.0.0.1).", true);

  button.disabled = true;
  result.hidden = true;
  try {
    say("Encrypting on your device…");
    const linkKey = newLinkKey();
    const key = await fileKey(linkKey, passphrase);
    const meta = await seal(key, new TextEncoder().encode(JSON.stringify({ name: file.name, type: file.type })), "meta");
    const body = new FormData();
    body.append("blob", new Blob([await seal(key, await file.arrayBuffer(), "file")]), "blob");
    body.append("meta", toBase64(meta));
    body.append("passphrase", passphrase ? "1" : "0");
    body.append("expires", document.getElementById("expires").value);
    body.append("max_downloads", document.getElementById("max_downloads").value);

    progress.hidden = false;
    progress.value = 0;
    say("Uploading the locked file…");
    const reply = await upload(body);

    // The name is stored locally too, so this list can show it even when a passphrase was used.
    remember(reply.id, { key: toUrlKey(linkKey), name: file.name });
    linkBox.value = linkFor(reply.id, toUrlKey(linkKey));
    result.hidden = false;
    say(passphrase ? "Ready. Send the passphrase separately from the link." : "Ready. Anyone with this link can open the file.");
    form.reset();
    document.getElementById("chosen").textContent = "";
    linkBox.focus();
    linkBox.select();
    refresh();
  } catch (error) {
    say(error.message, true);
  } finally {
    progress.hidden = true;
    button.disabled = false;
  }
});

document.getElementById("copy-new").addEventListener("click", (e) => copy(linkBox.value, e.target));

// ---- live list ----
const names = new Map();
async function nameOf(share) {
  const saved = keys()[share.id];
  if (saved?.name) return saved.name;
  if (!saved || share.has_passphrase) return "Locked file";
  if (!names.has(share.id)) {
    try {
      const key = await fileKey(fromUrlKey(saved.key), "");
      names.set(share.id, JSON.parse(new TextDecoder().decode(await open(key, fromBase64(share.meta), "meta"))).name);
    } catch { names.set(share.id, "Locked file"); }
  }
  return names.get(share.id);
}

const LABELS = { active: "Active", revoked: "Cancelled", expired: "Expired", used: "Limit reached" };
let lastRendered = "";
let seen = null; // id:type:time of events already announced

function announce(shares, titles) {
  const events = shares.flatMap((s) => s.events.map((e) => ({ ...e, id: s.id })));
  const stamp = (e) => `${e.id}:${e.type}:${e.at}`;
  if (seen) {
    events.filter((e) => !seen.has(stamp(e))).sort((a, b) => a.at.localeCompare(b.at)).forEach((e) => {
      const what = e.type === "downloaded" ? "was just downloaded" : "was just opened";
      feed.prepend(el("li", { textContent: `${titles.get(e.id)} ${what} · ${new Date(e.at).toLocaleTimeString()}` }));
      while (feed.children.length > 5) feed.lastChild.remove();
    });
  }
  seen = new Set(events.map(stamp));
}

function row(share, title) {
  const saved = keys()[share.id];
  const active = share.status === "active";
  const actions = el("div", { className: "link-actions" });
  if (active && saved) {
    const control = el("button", { type: "button", className: "btn small", textContent: "Copy link" });
    control.addEventListener("click", () => copy(linkFor(share.id, saved.key), control));
    actions.append(control);
  }
  const end = el("button", { type: "button", className: `btn small ${active ? "danger" : "quiet"}`, textContent: active ? "Cancel link" : "Remove" });
  end.setAttribute("aria-label", `${end.textContent}: ${title}`);
  end.addEventListener("click", async () => {
    // Cancelling is permanent, so it takes a second click.
    if (active && end.dataset.armed !== "1") {
      end.dataset.armed = "1";
      end.textContent = "Click again to cancel";
      setTimeout(() => { end.dataset.armed = ""; end.textContent = "Cancel link"; }, 4000);
      return;
    }
    try {
      await api(`/api/shares/${share.id}/${active ? "revoke" : "remove"}`, { method: "POST" });
      if (!active) remember(share.id, null);
      refresh(true);
    } catch (error) { say(error.message, true); }
  });
  actions.append(end);

  const facts = [
    humanSize(share.size),
    `${share.views} opened`,
    `${share.downloads} of ${share.max_downloads} downloads`,
    share.has_passphrase ? "passphrase" : "link only",
  ];
  const clock = el("span", { className: "clock", textContent: active ? timeLeft(share.expires_at) : "" });
  clock.dataset.expires = active ? share.expires_at : "";
  return el("li", { className: `link-row ${share.status}` },
    el("div", { className: "link-main" },
      el("strong", { textContent: title }),
      el("p", { textContent: facts.join(" · ") })),
    el("div", { className: "link-state" }, el("span", { className: "badge", textContent: LABELS[share.status] }), clock),
    actions);
}

let timer;
let busy = false;
async function refresh(force = false) {
  clearTimeout(timer);
  if (busy) return;
  busy = true;
  const dot = document.getElementById("connection");
  try {
    const data = await (await api("/api/shares")).json();
    const titles = new Map(await Promise.all(data.shares.map(async (s) => [s.id, await nameOf(s)])));
    announce(data.shares, titles);
    const snapshot = JSON.stringify(data.shares);
    if (force || snapshot !== lastRendered) {
      lastRendered = snapshot;
      list.replaceChildren(...data.shares.map((s) => row(s, titles.get(s.id))));
    }
    document.getElementById("empty").hidden = data.shares.length > 0;
    document.getElementById("space").textContent = `${humanSize(data.used)} of ${humanSize(data.quota)} in active links`;
    dot.textContent = "Live";
    dot.classList.remove("bad");
  } catch (error) {
    if (error.status === 401) return location.assign("/login");
    dot.textContent = "Reconnecting…";
    dot.classList.add("bad");
  } finally {
    busy = false;
  }
  if (!document.hidden) timer = setTimeout(refresh, POLL_MS);
}

document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
setInterval(() => document.querySelectorAll(".clock[data-expires]").forEach((c) => {
  if (c.dataset.expires) c.textContent = timeLeft(c.dataset.expires);
}), 1000);
refresh();
