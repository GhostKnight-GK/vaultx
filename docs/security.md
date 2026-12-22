# Security

| Area | Implementation |
| --- | --- |
| Encryption | AES-256-GCM in the browser, new key and IVs for every share |
| Passphrase | PBKDF2-SHA256, 600,000 rounds, salted with the link key |
| Link ids | 128-bit random |
| Removal | ciphertext deleted on cancel, expiry or last download |
| Accounts | bcrypt, lockout, single-use 30 minute recovery links |
| Requests | CSRF tokens, content security policy, no framing |

## What it does not protect against

- Anyone holding the whole link (and passphrase, if set) can open the file.
- Whoever controls the web server could serve altered JavaScript that steals keys. This is true
  of every browser-based end-to-end service.
- The server sees who sent, when, file sizes and download times.
- Files are not virus scanned, and a public site lets anyone register and share. Add abuse
  reporting and email verification before opening it widely.
- A download counts when the encrypted bytes are sent, even if the transfer then fails.
