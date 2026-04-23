import pytest

pytestmark = pytest.mark.asyncio


async def test_register_success(client):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "new@example.com",
        "username": "newuser",
        "password": "password123",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert "access_token" in data
    assert data["user"]["email"] == "new@example.com"


async def test_register_duplicate_email(client):
    payload = {"email": "dup@example.com", "username": "user1", "password": "pass1234"}
    await client.post("/api/v1/auth/register", json=payload)
    payload["username"] = "user2"
    resp = await client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 400
    assert "Email already registered" in resp.json()["detail"]


async def test_register_duplicate_username(client):
    await client.post("/api/v1/auth/register", json={
        "email": "a@example.com", "username": "same", "password": "pass1234"
    })
    resp = await client.post("/api/v1/auth/register", json={
        "email": "b@example.com", "username": "same", "password": "pass1234"
    })
    assert resp.status_code == 400
    assert "Username already taken" in resp.json()["detail"]


async def test_login_success(client):
    await client.post("/api/v1/auth/register", json={
        "email": "login@example.com", "username": "loginuser", "password": "mypassword"
    })
    resp = await client.post("/api/v1/auth/login", json={
        "email": "login@example.com", "password": "mypassword"
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


async def test_login_wrong_password(client):
    await client.post("/api/v1/auth/register", json={
        "email": "wp@example.com", "username": "wpuser", "password": "correct"
    })
    resp = await client.post("/api/v1/auth/login", json={
        "email": "wp@example.com", "password": "wrong"
    })
    assert resp.status_code == 401


async def test_login_unknown_email(client):
    resp = await client.post("/api/v1/auth/login", json={
        "email": "nobody@example.com", "password": "whatever"
    })
    assert resp.status_code == 401


async def test_get_profile_authenticated(auth_client):
    client, user = auth_client
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 200
    assert resp.json()["email"] == user["email"]


async def test_get_profile_unauthenticated(client):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 403


async def test_register_weak_password(client):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "weak@example.com", "username": "weakuser", "password": "short"
    })
    assert resp.status_code == 422


async def test_register_invalid_email(client):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "not-an-email", "username": "user", "password": "password123"
    })
    assert resp.status_code == 422
