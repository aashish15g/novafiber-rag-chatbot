from conftest import login


def create_customer(client, email):
    assert client.post("/api/auth/register", json={
        "email": email, "password": "TestPassword123!"
    }).status_code == 201
    assert login(client, email).status_code == 200


def draft(client):
    response = client.post("/api/tickets/drafts", json={
        "subject": "No internet", "description": "The router is showing a red light."
    })
    assert response.status_code == 201
    return response.json()


def test_ticket_requires_confirmation_and_is_idempotent(anonymous_client):
    client = anonymous_client
    create_customer(client, "customer@example.com")
    ticket = draft(client)
    ticket_id = ticket["ticket_id"]
    assert ticket["status"] == "draft"
    assert client.get("/api/tickets").json() == []
    assert client.get(f"/api/tickets/{ticket_id}").status_code == 404
    assert client.post(f"/api/tickets/{ticket_id}/confirm").json()["status"] == "open"
    assert client.post(f"/api/tickets/{ticket_id}/confirm").json()["ticket_id"] == ticket_id
    assert len(client.get("/api/tickets").json()) == 1
    assert client.get(f"/api/tickets/{ticket_id}").json()["status"] == "open"
    canceled = draft(client)["ticket_id"]
    assert client.delete(f"/api/tickets/{canceled}/draft").status_code == 204
    assert client.post(f"/api/tickets/{canceled}/confirm").status_code == 404


def test_ticket_access_and_admin_update(client):
    assert client.get("/api/tickets/admin").json() == []
    create_customer(client, "first@example.com")
    own = draft(client)["ticket_id"]
    pending = draft(client)["ticket_id"]
    assert client.post(f"/api/tickets/{own}/confirm").status_code == 200
    assert client.patch(f"/api/tickets/{own}/status", json={"status": "resolved"}).status_code == 403
    assert client.get("/api/tickets/admin").status_code == 403

    create_customer(client, "second@example.com")
    assert client.get("/api/tickets").json() == []
    assert client.get(f"/api/tickets/{own}").status_code == 404
    assert client.post(f"/api/tickets/{pending}/confirm").status_code == 404
    assert client.delete(f"/api/tickets/{pending}/draft").status_code == 404

    assert login(client, "admin@example.com").status_code == 200
    assert len(client.get("/api/tickets/admin").json()) == 1
    assert client.patch(f"/api/tickets/{own}/status", json={"status": "resolved"}).json()["status"] == "resolved"
    assert client.patch(f"/api/tickets/{pending}/status", json={"status": "open"}).status_code == 404
    assert login(client, "first@example.com").status_code == 200
    assert client.get(f"/api/tickets/{own}").json()["status"] == "resolved"


def test_ticket_requests_validate_auth_csrf_and_payload(anonymous_client):
    client = anonymous_client
    assert client.get("/api/tickets").status_code == 401
    create_customer(client, "customer@example.com")
    assert client.post("/api/tickets/drafts", json={"subject": "  ", "description": "    "}).status_code == 422
    assert client.post("/api/tickets/drafts", json={"subject": "Router", "description": "No internet",
                                                   "user_id": "other"}).status_code == 422
    client.headers.pop("X-CSRF-Token")
    assert client.post("/api/tickets/drafts", json={"subject": "Router", "description": "No internet"}).status_code == 403


def test_tracking_pages_are_protected(client):
    assert client.get("/tickets").status_code == 200
    assert client.get("/admin/tickets").status_code == 200
    assert "ticket-list" in client.get("/tickets").text
    assert client.get("/static/js/tickets.js").status_code == 200
    create_customer(client, "ordinary@example.com")
    assert client.get("/tickets").status_code == 200
    assert client.get("/admin/tickets").status_code == 403
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/tickets", follow_redirects=False).status_code == 303
