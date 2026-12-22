# VaultX

Send a file that only the person you choose can open. Files are encrypted in the browser,
shared by a link that expires, and you watch within seconds when it is opened or downloaded.

Flask, MongoDB, Web Crypto (AES-256-GCM). By G. Ganesh, R. Nithin and M. Siri.

## Run on your computer (Windows, PowerShell)

MongoDB must be running on `127.0.0.1:27017`.

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
Copy-Item .env.example .env   # first time only, then set SECRET_KEY
.\.venv\Scripts\python app.py
```

Open http://127.0.0.1:5000. For a local demo account: `.\.venv\Scripts\python scripts\seed_demo.py`.
Links made locally only work on this computer.

## Put it online (free tiers)

1. **Database:** create a MongoDB Atlas free cluster, add a database user, allow your host's
   addresses under Network Access, and copy the connection string.
2. **Code:** push this folder to a GitHub repository (`.env`, `instance/` and the backup are ignored).
3. **Host:** on Render choose New, Blueprint, and pick the repository (`render.yaml` sets it up).
   Enter `MONGO_URI` and `APP_BASE_URL` when asked.
4. Open the site over HTTPS, register, and send yourself a test file.

Free hosts sleep when idle, and a free Atlas cluster holds about 512 MB.
For password-reset emails set the `SMTP_*` variables. Without them reset links are only written
to a file on the server, so users cannot recover accounts.

## Checks

```powershell
.\.venv\Scripts\pip install -r requirements-dev.txt
.\.venv\Scripts\ruff check .
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python scripts\e2e_check.py   # real send and receive, needs Microsoft Edge
```

## Explaining the project

1. The browser makes a random 256-bit key and encrypts the file and its name.
2. Only the encrypted bytes are uploaded and stored in MongoDB (GridFS).
3. The key goes in the link after `#`. Browsers do not send that part to servers.
4. The recipient's browser downloads the encrypted bytes and decrypts them with that key.

Details: [docs/](docs/). The first version (server-side encrypted storage) is in `_v1_backup/`.
