import pytest

pytestmark = pytest.mark.asyncio


async def test_create_short_url_anonymous(client):
    response = await client.post("/api/v1/urls", json={"long_url": "https://example.com/some/long/path"})
    assert response.status_code == 201
    body = response.json()
    assert len(body["short_code"]) == 7
    assert body["long_url"] == "https://example.com/some/long/path"
    assert body["click_count"] == 0


async def test_create_short_url_with_custom_alias(client):
    response = await client.post(
        "/api/v1/urls", json={"long_url": "https://example.com", "custom_alias": "my-alias"}
    )
    assert response.status_code == 201
    assert response.json()["short_code"] == "my-alias"


async def test_custom_alias_collision_returns_409(client):
    payload = {"long_url": "https://example.com", "custom_alias": "taken"}
    first = await client.post("/api/v1/urls", json=payload)
    assert first.status_code == 201

    second = await client.post("/api/v1/urls", json=payload)
    assert second.status_code == 409


async def test_invalid_url_rejected(client):
    response = await client.post("/api/v1/urls", json={"long_url": "not-a-url"})
    assert response.status_code == 422


async def test_redirect_follows_to_long_url(client):
    create = await client.post("/api/v1/urls", json={"long_url": "https://example.com/target"})
    short_code = create.json()["short_code"]

    response = await client.get(f"/{short_code}", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "https://example.com/target"


async def test_redirect_unknown_code_returns_404(client):
    response = await client.get("/does-not-exist", follow_redirects=False)
    assert response.status_code == 404


async def test_custom_alias_rejects_unsafe_characters(client):
    response = await client.post(
        "/api/v1/urls", json={"long_url": "https://example.com", "custom_alias": "bad alias!"}
    )
    assert response.status_code == 422
