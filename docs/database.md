# Database (`vaultx_share`)

| Collection | Contents |
| --- | --- |
| users | full_name, email, username, password_hash, account_status, session_version |
| shares | user_id, size, meta (encrypted name and type), has_passphrase, limits, counts, status, expires_at, events |
| fs.files, fs.chunks | encrypted file bytes (GridFS), keyed by share id |
| recovery_tokens | hashed single-use reset tokens |
| security_logs | account activity |
| attempts | rate-limit windows |
