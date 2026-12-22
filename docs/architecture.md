# Architecture

    Sender's browser  --ciphertext-->  Flask  -->  MongoDB (shares + GridFS)
    Recipient browser <--ciphertext--  Flask
    link key: sender -> recipient, inside the link after "#", never through the server

- `app/static/js`: `crypto.js` (encryption), `send.js` (sender, live list), `receive.js`.
- `app/routes`: pages, accounts, recovery and the share API.
- `app/database`: all MongoDB queries, including atomic download claiming.

Live updates are a poll every 3 seconds, paused while the tab is hidden. That needs no extra
server software and works on any host.
