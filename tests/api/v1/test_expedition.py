import datetime
from typing import Any

from httpx import AsyncClient
import pytest

from app.models.expedition import Expedition, ExpeditionStatus
from app.models.expedition_member import ExpeditionMember, InvitationState
from app.models.user import User
from app.services.expedition_member_service import ExpeditionMemberService
from app.services.expedition_service import ExpeditionService


EXPEDITIONS_ENDPOINT = "/v1/expeditions/"


def create_expedition_data() -> dict[str, Any]:
    return {
        "title": "Test Expedition",
        "description": "Test Expedition Description",
        "start_at": str(datetime.datetime.now(tz=datetime.UTC)),
        "capacity": 2,
    }


@pytest.fixture
async def expedition(
    client: AsyncClient,
    chief_auth_headers: dict[str, str],
    expedition_service: ExpeditionService,
) -> Expedition:
    response = await client.post(
        EXPEDITIONS_ENDPOINT,
        json=create_expedition_data(),
        headers=chief_auth_headers,
    )

    body = response.json()

    expedition = await expedition_service.get_by_id(body["id"])

    if expedition is None:
        raise ValueError("Expedition doesn't exists")

    return expedition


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


async def test_chief_can_add_expedition_member(
    client: AsyncClient,
    chief_auth_headers: dict[str, str],
    expedition: Expedition,
    member_user: User,
):
    response = await client.post(
        EXPEDITIONS_ENDPOINT + f"{expedition.id}/expedition_members/",
        json={"user_id": member_user.id},
        headers=chief_auth_headers,
    )

    body = response.json()

    assert body["user_id"] == member_user.id
    assert body["expedition_id"] == expedition.id
    assert body["expedition"]["id"] == expedition.id
    assert body["state"] == InvitationState.INVITED.value


async def test_chief_cannot_add_expedition_member_twice(
    client: AsyncClient,
    chief_auth_headers: dict[str, str],
    expedition: Expedition,
    member_user: User,
):
    response = await client.post(
        EXPEDITIONS_ENDPOINT + f"{expedition.id}/expedition_members/",
        json={"user_id": member_user.id},
        headers=chief_auth_headers,
    )

    assert response.status_code == 201

    response = await client.post(
        EXPEDITIONS_ENDPOINT + f"{expedition.id}/expedition_members/",
        json={"user_id": member_user.id},
        headers=chief_auth_headers,
    )

    assert response.status_code == 409


@pytest.fixture
async def expedition_member(
    client: AsyncClient,
    expedition: Expedition,
    chief_auth_headers: dict[str, str],
    member_user: User,
    expedition_member_service: ExpeditionMemberService,
) -> ExpeditionMember:
    response = await client.post(
        EXPEDITIONS_ENDPOINT + f"{expedition.id}/expedition_members/",
        json={"user_id": member_user.id},
        headers=chief_auth_headers,
    )

    body = response.json()

    expedition_member = await expedition_member_service.get(id=body["id"])

    return expedition_member[0]


EXPEDITION_MEMBER_ENDPOINT = "/v1/expedition_members/"


async def test_member_can_accept_invitation(
    client: AsyncClient,
    expedition_member: ExpeditionMember,
    member_auth_headers: dict[str, str],
    expedition_member_service: ExpeditionMemberService,
):
    response = await client.patch(
        f"{EXPEDITION_MEMBER_ENDPOINT}{expedition_member.id}/",
        json={"state": InvitationState.CONFIRMED.value},
        headers=member_auth_headers,
    )

    assert response.status_code == 200

    expedition_member_after_update = await expedition_member_service.get(
        id=expedition_member.id
    )

    assert expedition_member_after_update[0].state == InvitationState.CONFIRMED
    assert expedition_member_after_update[0].confirmed_at is not None


async def test_member_cant_accept_invitation_twice(
    client: AsyncClient,
    expedition_member: ExpeditionMember,
    member_auth_headers: dict[str, str],
):
    response = await client.patch(
        f"{EXPEDITION_MEMBER_ENDPOINT}{expedition_member.id}/",
        json={"state": InvitationState.CONFIRMED.value},
        headers=member_auth_headers,
    )

    assert response.status_code == 200

    response = await client.patch(
        f"{EXPEDITION_MEMBER_ENDPOINT}{expedition_member.id}/",
        json={"state": InvitationState.CONFIRMED.value},
        headers=member_auth_headers,
    )

    assert response.status_code == 409


async def test_chief_cant_accept_invitations(
    client: AsyncClient,
    expedition_member: ExpeditionMember,
    chief_auth_headers: dict[str, str],
):
    response = await client.patch(
        f"{EXPEDITION_MEMBER_ENDPOINT}{expedition_member.id}/",
        json={"state": InvitationState.CONFIRMED.value},
        headers=chief_auth_headers,
    )

    assert response.status_code == 403
