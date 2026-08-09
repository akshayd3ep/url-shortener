import pytest

pytestmark = pytest.mark.asyncio


async def test_register_and_login(client):
    register = await client.post(
        "/api/v1/auth/register", json={"email": "user@example.com", "password": "supersecret123"}
    )
    assert register.status_code == 201
    assert register.json()["email"] == "user@example.com"

    login = await client.post(
        "/api/v1/auth/login", json={"email": "user@example.com", "password": "supersecret123"}
    )
    assert login.status_code == 200
    body = login.json()
    assert "access_token" in body
    assert "refresh_token" in body


async def test_duplicate_registration_returns_409(client):
    payload = {"email": "dupe@example.com", "password": "supersecret123"}
    first = await client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    second = await client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409


async def test_login_wrong_password_returns_401(client):
    await client.post("/api/v1/auth/register", json={"email": "a@example.com", "password": "correctpass123"})
    response = await client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "wrongpass123"})
    assert response.status_code == 401


async def test_authenticated_url_creation_and_listing(client):
    await client.post("/api/v1/auth/register", json={"email": "owner@example.com", "password": "supersecret123"})
    login = await client.post("/api/v1/auth/login", json={"email": "owner@example.com", "password": "supersecret123"})
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    await client.post("/api/v1/urls", json={"long_url": "https://example.com/1"}, headers=headers)
    await client.post("/api/v1/urls", json={"long_url": "https://example.com/2"}, headers=headers)

    listing = await client.get("/api/v1/urls", headers=headers)
    assert listing.status_code == 200
    assert listing.json()["total"] == 2


async def test_list_urls_requires_auth(client):
    response = await client.get("/api/v1/urls")
    assert response.status_code == 401
