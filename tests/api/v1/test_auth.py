from httpx import AsyncClient

from app.models.user import User

LOGIN_ENDPOINT = "/v1/auth/login"


async def test_login_success(client: AsyncClient, chief_user: User):
    response = await client.post(
        LOGIN_ENDPOINT,
        data={
            "username": chief_user.email,
            "password": "password123",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert "access_token" in body
    assert body["token_type"] == "bearer"


async def test_login_wrong_password(client: AsyncClient, chief_user: User):
    response = await client.post(
        LOGIN_ENDPOINT,
        data={
            "username": chief_user.email,
            "password": "wrongpassword",
        },
    )
    assert response.status_code == 401


async def test_login_unknown_email(client: AsyncClient, chief_user: User):
    response = await client.post(
        LOGIN_ENDPOINT,
        data={
            "username": "nobody@example.com",
            "password": "password123",
        },
    )

    assert response.status_code == 401
