from datetime import UTC, datetime, timedelta

from conftest import CIPHERTEXT, login, register, share


def make(client, **fields):
    response = share(client, **fields)
    assert response.status_code == 201, response.json
    return response.json["id"]


def test_recipient_needs_no_account_and_gets_the_same_bytes(app, client, db):
    share_id = make(client)
    visitor = app.test_client()
    assert visitor.get(f"/s/{share_id}").status_code == 200
    info = visitor.get(f"/api/s/{share_id}").json
    assert info["downloads_left"] == 5 and info["size"] == len(CIPHERTEXT) - 28
    assert visitor.post(f"/api/s/{share_id}/opened").status_code == 204
    assert visitor.post(f"/api/s/{share_id}/download").data == CIPHERTEXT
    mine = client.get("/api/shares").json["shares"][0]
    assert (mine["views"], mine["downloads"]) == (1, 1)
    assert [e["type"] for e in mine["events"]] == ["opened", "downloaded"]


def test_last_download_destroys_the_data(app, client, db):
    share_id = make(client, max_downloads="1")
    visitor = app.test_client()
    assert visitor.post(f"/api/s/{share_id}/download").status_code == 200
    assert visitor.post(f"/api/s/{share_id}/download").status_code == 410
    assert "download limit" in visitor.get(f"/api/s/{share_id}").json["error"]
    assert db.fs.files.count_documents({}) == 0 and db.fs.chunks.count_documents({}) == 0


def test_cancel_and_expiry_destroy_the_data(client, db):
    cancelled, expired = make(client), make(client)
    assert client.post(f"/api/shares/{cancelled}/revoke").status_code == 200
    db.shares.update_one({"_id": expired},
                         {"$set": {"expires_at": datetime.now(UTC) - timedelta(seconds=1)}})
    assert client.get(f"/api/s/{cancelled}").status_code == 410
    assert client.get(f"/api/s/{expired}").status_code == 410
    assert client.post(f"/api/s/{expired}/download").status_code == 410
    client.get("/api/shares")  # sweeps expired links
    assert db.fs.files.count_documents({}) == 0
    assert client.post(f"/api/shares/{cancelled}/remove").status_code == 200
    assert db.shares.count_documents({}) == 1


def test_only_the_owner_can_manage_a_link(app, client):
    share_id = make(client)
    stranger = app.test_client()
    assert stranger.get("/api/shares").status_code == 401
    assert share(stranger).status_code == 401
    register(stranger, "mallory")
    login(stranger, "mallory")
    assert stranger.get("/api/shares").json["shares"] == []
    assert stranger.post(f"/api/shares/{share_id}/revoke").status_code == 404
    assert client.post(f"/api/shares/{share_id}/remove").status_code == 404  # still active


def test_bad_requests_and_limits(client, db):
    assert share(client, expires="1y").status_code == 400
    assert share(client, max_downloads="1000").status_code == 400
    assert share(client, meta="not base64!").status_code == 400
    assert share(client, data=b"x" * 28).status_code == 400
    assert share(client, data=b"x" * (4096 + 29)).status_code == 413
    codes = [share(client, data=b"x" * 4000).status_code for _ in range(3)]
    assert codes == [201, 201, 409]


def test_polling_does_not_keep_an_idle_session_alive(client):
    assert "Set-Cookie" not in client.get("/api/shares").headers
    assert "Set-Cookie" in client.get("/dashboard").headers


def test_pages_render(client):
    for url in ("/", "/dashboard", "/settings", "/robots.txt", "/sitemap.xml", "/s/anything"):
        assert client.get(url).status_code == 200, url
    assert client.get("/nope").status_code == 404
    assert client.get("/api/s/unknown").status_code == 404


def test_database_outage_gives_a_clear_503(app):
    from pymongo import MongoClient

    real = app.extensions["mongo"]
    app.extensions["mongo"] = MongoClient("mongodb://127.0.0.1:1", serverSelectionTimeoutMS=200)
    try:
        response = app.test_client().get("/login")
        assert response.status_code == 503 and "cannot reach MongoDB" in response.text
    finally:
        app.extensions["mongo"] = real
