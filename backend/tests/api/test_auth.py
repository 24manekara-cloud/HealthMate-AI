"""
Tests for auth endpoints.
"""


def test_register_user(client):
    resp = client.post("/api/v1/auth/register", json={
        "email": "test@example.com",
        "password": "testpassword123"
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "test@example.com"
    assert "id" in data


def test_register_duplicate_email(client):
    client.post("/api/v1/auth/register", json={
        "email": "dup@example.com",
        "password": "pass123"
    })
    resp = client.post("/api/v1/auth/register", json={
        "email": "dup@example.com",
        "password": "pass123"
    })
    assert resp.status_code == 409


def test_login_success(client):
    client.post("/api/v1/auth/register", json={
        "email": "login@example.com",
        "password": "mypassword"
    })
    resp = client.post("/api/v1/auth/login", data={
        "username": "login@example.com",
        "password": "mypassword"
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


def test_login_wrong_password(client):
    client.post("/api/v1/auth/register", json={
        "email": "wrong@example.com",
        "password": "correct"
    })
    resp = client.post("/api/v1/auth/login", data={
        "username": "wrong@example.com",
        "password": "incorrect"
    })
    assert resp.status_code == 401


def test_get_me(client):
    client.post("/api/v1/auth/register", json={
        "email": "me@example.com",
        "password": "pass123"
    })
    login = client.post("/api/v1/auth/login", data={
        "username": "me@example.com",
        "password": "pass123"
    })
    token = login.json()["access_token"]
    resp = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["email"] == "me@example.com"
