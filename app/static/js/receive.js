// Recipient page: fetch the locked file and open it here, in the browser.
import { api, humanSize, timeLeft } from "./common.js";
import { fileKey, fromBase64, fromUrlKey, open } from "./crypto.js";

const root = document.getElementById("receive");
const id = root.dataset.share;
const title = document.getElementById("title");
const note = document.getElementById("note");
const form = document.getElementById("open-form");
const facts = document.getElementById("facts");
const passField = document.getElementById("pass-field");
const passphrase = document.getElementById("passphrase");
const button = form.querySelector('button[type="submit"]');

let share;
let linkKey;
let key;
let details; // decrypted name and type
let locked; // ciphertext, kept so it is only fetched once
let finished = false;
let timer;

function stop(heading, message) {
  finished = true;
  clearTimeout(timer);
  title.textContent = heading;
  note.textContent = message;
  form.hidden = true;
}

function describe() {
  facts.textContent = `${humanSize(share.size)} · ${share.downloads_left} download(s) left · ${timeLeft(share.expires_at)}`;
}

async function unlock(secret) {
  const candidate = await fileKey(linkKey, secret);
  details = JSON.parse(new TextDecoder().decode(await open(candidate, fromBase64(share.meta), "meta")));
  key = candidate;
  title.textContent = details.name;
  passField.hidden = true;
  button.textContent = "Download file";
}

async function watch() {
  if (finished || locked) return;
  try {
    share = await (await api(`/api/s/${id}`)).json();
    describe();
  } catch (error) {
    if (error.status === 404 || error.status === 410) return stop("Link unavailable", error.message);
  }
  timer = setTimeout(watch, 3000);
}

async function start() {
  if (!window.isSecureContext) return stop("Secure connection needed", "Open this link over HTTPS.");
  try { linkKey = fromUrlKey(location.hash.slice(1)); } catch { linkKey = null; }
  if (linkKey?.length !== 32) return stop("Incomplete link", "The part after # is missing or damaged. Ask the sender for the full link.");
  try {
    share = await (await api(`/api/s/${id}`)).json();
  } catch (error) {
    return stop("Link unavailable", error.message);
  }
  describe();
  if (share.has_passphrase) {
    title.textContent = "A locked file for you";
    note.textContent = "The sender protected it with a passphrase.";
    passField.hidden = false;
    button.textContent = "Unlock";
  } else {
    try { await unlock(""); } catch { return stop("Cannot open", "The key in this link does not match the file."); }
    note.textContent = "It will be decrypted on your device.";
  }
  form.hidden = false;
  api(`/api/s/${id}/opened`, { method: "POST" }).catch(() => {});
  timer = setTimeout(watch, 3000);
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  button.disabled = true;
  try {
    if (!key) {
      try { await unlock(passphrase.value); note.textContent = "Unlocked."; }
      catch { note.textContent = "Wrong passphrase. Try again."; }
      return;
    }
    note.textContent = "Downloading and decrypting…";
    locked ??= new Uint8Array(await (await api(`/api/s/${id}/download`, { method: "POST" })).arrayBuffer());
    const plain = await open(key, locked, "file");
    const url = URL.createObjectURL(new Blob([plain], { type: "application/octet-stream" }));
    const anchor = Object.assign(document.createElement("a"), { href: url, download: details.name });
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
    finished = true;
    clearTimeout(timer);
    note.textContent = "Saved to your downloads. The file was checked and has not been altered.";
    button.textContent = "Save again";
    facts.textContent = humanSize(share.size);
  } catch (error) {
    if (error.status === 410) return stop("Link unavailable", error.message);
    note.textContent = error.status ? error.message : "The file failed its integrity check and was not saved.";
  } finally {
    button.disabled = false;
  }
});

window.addEventListener("hashchange", () => location.reload());
start();
