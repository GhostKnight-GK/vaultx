// All encryption happens here, in the browser (AES-256-GCM via Web Crypto).
// The link key lives after "#" in the share link, which browsers never send to a server.
const ITERATIONS = 600000;

export const toBase64 = (bytes) => {
  let text = "";
  bytes.forEach((b) => { text += String.fromCharCode(b); });
  return btoa(text);
};
export const fromBase64 = (text) => Uint8Array.from(atob(text), (c) => c.charCodeAt(0));
export const toUrlKey = (bytes) => toBase64(bytes).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
export const fromUrlKey = (text) => fromBase64(text.replace(/-/g, "+").replace(/_/g, "/"));

export const newLinkKey = () => crypto.getRandomValues(new Uint8Array(32));

// With a passphrase, opening the file needs both the link key and the passphrase.
export async function fileKey(linkKey, passphrase) {
  if (!passphrase) return crypto.subtle.importKey("raw", linkKey, "AES-GCM", false, ["encrypt", "decrypt"]);
  const material = await crypto.subtle.importKey("raw", new TextEncoder().encode(passphrase), "PBKDF2", false, ["deriveKey"]);
  return crypto.subtle.deriveKey(
    { name: "PBKDF2", hash: "SHA-256", salt: linkKey, iterations: ITERATIONS },
    material, { name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"],
  );
}

// Output layout: 12-byte IV, then ciphertext with its authentication tag.
// "label" stops the name record and the file contents from being swapped.
export async function seal(key, data, label) {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const additionalData = new TextEncoder().encode(label);
  const sealed = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv, additionalData }, key, data));
  const out = new Uint8Array(12 + sealed.length);
  out.set(iv);
  out.set(sealed, 12);
  return out;
}

export async function open(key, sealed, label) {
  const additionalData = new TextEncoder().encode(label);
  return new Uint8Array(await crypto.subtle.decrypt(
    { name: "AES-GCM", iv: sealed.subarray(0, 12), additionalData }, key, sealed.subarray(12),
  ));
}
