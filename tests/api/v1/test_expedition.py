import datetime
from typing import Any

from httpx import AsyncClient

from app.api.v1 import expedition
from app.models.expedition import ExpeditionStatus
from app.models.user import User


EXPEDITIONS_ENDPOINT = "/v1/expeditions/"


def create_expedition_data() -> dict[str, Any]:
    return {
        "title": "Test Expedition",
        "description": "Test Expedition Description",
        "start_at": str(datetime.datetime.now(tz=datetime.UTC)),
        "capacity": 2,
    }


async def test_chief_can_create_expedition(
    client: AsyncClient,
    chief_user: User,
    chief_auth_headers: dict[str, str],
):
    expedition_data = create_expedition_data()

    response = await client.post(
        EXPEDITIONS_ENDPOINT,
        json=expedition_data,
        headers=chief_auth_headers,
    )

    assert response.status_code == 201

    body = response.json()

    assert body["status"] == ExpeditionStatus.DRAFT.value
    assert body["chief_id"] == chief_user.id
    assert body["capacity"] == expedition_data["capacity"]

    actual_start_at = datetime.datetime.fromisoformat(
        body["start_at"].replace("Z", "+00:00")
    )
    expected_start_at = datetime.datetime.fromisoformat(
        expedition_data["start_at"]
    )

    assert actual_start_at == expected_start_at
    assert body["title"] == expedition_data["title"]
    assert body["description"] == expedition_data["description"]
    assert body["end_at"] is None


async def test_member_cant_create_expedition(
    client: AsyncClient,
    member_auth_headers: dict[str, str],
):
    expedition_data = create_expedition_data()

    response = await client.post(
        EXPEDITIONS_ENDPOINT,
        json=expedition_data,
        headers=member_auth_headers,
    )

    assert response.status_code == 403
