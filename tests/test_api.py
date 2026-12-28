from fastapi.testclient import TestClient


def post(client: TestClient, headers: dict[str, str], **fields: object) -> dict[str, object]:
    payload = {"author": "Dana", "body": "Export is broken", **fields}
    response = client.post("/signals", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    body: dict[str, object] = response.json()
    return body


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_post_signal_needs_a_key(client: TestClient) -> None:
    response = client.post("/signals", json={"author": "a", "body": "b"})
    assert response.status_code == 401


def test_post_signal_stores_it_as_new(client: TestClient, ingest: dict[str, str]) -> None:
    created = post(client, ingest, source="email", tags=["bug"])
    assert created["status"] == "new"
    assert created["source"] == "email"
    assert created["tags"] == ["bug"]


def test_priority_defaults_to_normal(client: TestClient, ingest: dict[str, str]) -> None:
    assert post(client, ingest)["priority"] == "normal"


def test_priority_can_be_set_explicitly(client: TestClient, ingest: dict[str, str]) -> None:
    assert post(client, ingest, priority="high")["priority"] == "high"


def test_priority_rejects_unknown_values(client: TestClient, ingest: dict[str, str]) -> None:
    response = client.post(
        "/signals", json={"author": "a", "body": "b", "priority": "urgent"}, headers=ingest
    )
    assert response.status_code == 422


def test_post_signal_rejects_an_empty_body(client: TestClient, ingest: dict[str, str]) -> None:
    response = client.post("/signals", json={"author": "a", "body": ""}, headers=ingest)
    assert response.status_code == 422


def test_ingest_key_cannot_read_signals(client: TestClient, ingest: dict[str, str]) -> None:
    assert client.get("/signals", headers=ingest).status_code == 403
    assert client.get("/signals/export", headers=ingest).status_code == 403


def test_admin_lists_and_filters_signals(
    client: TestClient, ingest: dict[str, str], admin: dict[str, str]
) -> None:
    first = post(client, ingest)
    post(client, ingest, body="Second")
    client.patch(f"/signals/{first['id']}", json={"status": "archived"}, headers=admin)
    everything = client.get("/signals", headers=admin).json()
    archived = client.get("/signals", params={"status": "archived"}, headers=admin).json()
    assert len(everything) == 2
    assert [s["id"] for s in archived] == [first["id"]]


def test_patch_updates_only_the_given_fields(
    client: TestClient, ingest: dict[str, str], admin: dict[str, str]
) -> None:
    created = post(client, ingest, tags=["bug"])
    updated = client.patch(
        f"/signals/{created['id']}", json={"status": "triaged"}, headers=admin
    ).json()
    assert updated["status"] == "triaged"
    assert updated["tags"] == ["bug"]


def test_unknown_signal_is_404(client: TestClient, admin: dict[str, str]) -> None:
    assert client.get("/signals/999", headers=admin).status_code == 404


def test_export_returns_every_signal(
    client: TestClient, ingest: dict[str, str], admin: dict[str, str]
) -> None:
    post(client, ingest)
    post(client, ingest, body="Another")
    exported = client.get("/signals/export", headers=admin).json()
    assert [s["body"] for s in exported] == ["Export is broken", "Another"]


def test_build_and_fetch_a_digest(client: TestClient, admin: dict[str, str]) -> None:
    built = client.post("/digests/2026-W46", headers=admin)
    assert built.status_code == 200
    assert built.json()["summary"].startswith("# Inlet digest 2026-W46")
    assert client.get("/digests/2026-W46", headers=admin).json()["id"] == built.json()["id"]
    assert [d["week"] for d in client.get("/digests", headers=admin).json()] == ["2026-W46"]


def test_bad_week_is_422(client: TestClient, admin: dict[str, str]) -> None:
    assert client.post("/digests/last-week", headers=admin).status_code == 422


def test_admin_keys_are_issued_once_and_rotate(client: TestClient, admin: dict[str, str]) -> None:
    issued = client.post("/admin/keys", json={"name": "widget"}, headers=admin).json()
    token = issued["token"]
    assert (
        client.post(
            "/signals",
            json={"author": "a", "body": "b"},
            headers={"Authorization": f"Bearer {token}"},
        ).status_code
        == 201
    )
    listed = client.get("/admin/keys", headers=admin).json()
    assert all("token" not in k and "token_hash" not in k for k in listed)
    rotated = client.post(f"/admin/keys/{issued['id']}/rotate", headers=admin).json()
    assert rotated["token"] != token
    assert (
        client.post(
            "/signals",
            json={"author": "a", "body": "b"},
            headers={"Authorization": f"Bearer {token}"},
        ).status_code
        == 401
    )
