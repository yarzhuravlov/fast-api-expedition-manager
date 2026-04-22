import asyncio
import datetime
from typing import Any

from httpx import AsyncClient
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.expedition import Expedition, ExpeditionStatus
from app.models.expedition_member import ExpeditionMember, InvitationState
from app.models.user import User, UserRole
from app.services.expedition_member_service import ExpeditionMemberService
from app.services.expedition_service import ExpeditionService
from app.services.user_service import UserService
from tests.conftest import DEFAULT_PASSWORD, get_auth_headers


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


async def test_expeditions_list(
    client: AsyncClient,
    chief_user: User,
    chief_auth_headers: dict[str, str],
    user_service: UserService,
    expedition_service: ExpeditionService,
):
    chief_1 = await user_service.create(
        email="chief_1@email.com",
        name="chief_1",
        password=DEFAULT_PASSWORD,
        role=UserRole.CHIEF,
    )

    chief_1_auth_headers = await get_auth_headers(client, chief_1)

    (member_1,) = await create_n_members(user_service, 1)

    member_1_auth_headers = await get_auth_headers(client, member_1)

    chief_user_expedition_data = create_expedition_data()
    chief_user_expedition_data["title"] = "expedition_1"
    chief_user_expedition_data["start_at"] = datetime.datetime.fromisoformat(
        chief_user_expedition_data["start_at"]
    )

    chief_user_expedition = await expedition_service.create(
        **chief_user_expedition_data,
        chief=chief_user,
    )

    chief_1_expedition_data = create_expedition_data()
    chief_1_expedition_data["title"] = "expedition_1"
    chief_1_expedition_data["start_at"] = datetime.datetime.fromisoformat(
        chief_1_expedition_data["start_at"]
    )

    chief_1_expedition = await expedition_service.create(
        **chief_user_expedition_data,
        chief=chief_1,
    )

    # chief_user gets only chief_user_expedition
    response = await client.get(
        EXPEDITIONS_ENDPOINT, headers=chief_auth_headers
    )

    body = response.json()

    assert len(body) == 1
    assert body[0]["id"] == chief_user_expedition.id

    # chief_1 gets only chief_1_expedition
    response = await client.get(
        EXPEDITIONS_ENDPOINT, headers=chief_1_auth_headers
    )

    body = response.json()

    assert len(body) == 1
    assert body[0]["id"] == chief_1_expedition.id

    # member doesn't get any expedition before invitation

    response = await client.get(
        EXPEDITIONS_ENDPOINT, headers=member_1_auth_headers
    )

    body = response.json()

    assert len(body) == 0

    # after invitation member get expedition in list

    await invite_member(
        client,
        chief_auth_headers,
        chief_user_expedition,
        member_1,
    )

    response = await client.get(
        EXPEDITIONS_ENDPOINT, headers=member_1_auth_headers
    )

    body = response.json()

    assert len(body) == 1
    assert body[0]["id"] == chief_user_expedition.id


async def test_expedition_members_list(
    client: AsyncClient,
    chief_auth_headers: dict[str, str],
    expedition: Expedition,
    user_service: UserService,
):
    member_1, member_2 = await create_n_members(user_service, 2)

    member_1_auth_headers = await get_auth_headers(client, member_1)

    # chief cannot get members list

    response = await client.get(
        EXPEDITION_MEMBER_ENDPOINT, headers=chief_auth_headers
    )

    assert response.status_code == 403

    # member get only expedition member records where user_id == member.id

    expedition_member_1_id = await invite_member(
        client, chief_auth_headers, expedition, member_1
    )

    await invite_member(client, chief_auth_headers, expedition, member_2)

    response = await client.get(
        EXPEDITION_MEMBER_ENDPOINT,
        headers=member_1_auth_headers,
    )

    assert response.status_code == 200

    body = response.json()

    assert len(body) == 1
    assert body[0]["id"] == expedition_member_1_id
    assert body[0]["user_id"] == member_1.id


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
        json={"member_email": member_user.email},
        headers=chief_auth_headers,
    )
    assert response.status_code == 201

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
        json={"member_email": member_user.email},
        headers=chief_auth_headers,
    )

    assert response.status_code == 201

    response = await client.post(
        EXPEDITIONS_ENDPOINT + f"{expedition.id}/expedition_members/",
        json={"member_email": member_user.email},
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
        json={"member_email": member_user.email},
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
    session_factory: async_sessionmaker[AsyncSession],
):
    response = await client.patch(
        f"{EXPEDITION_MEMBER_ENDPOINT}{expedition_member.id}/",
        json={"state": InvitationState.CONFIRMED.value},
        headers=member_auth_headers,
    )

    assert response.status_code == 200

    async with session_factory() as fresh_session:
        result = await fresh_session.get(
            ExpeditionMember, expedition_member.id
        )
        assert result is not None
        assert result.state == InvitationState.CONFIRMED
        assert result.confirmed_at is not None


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


async def invite_member(
    client: AsyncClient,
    chief_auth_headers: dict[str, str],
    expedition: Expedition,
    member_user: User,
) -> int:
    response = await client.post(
        EXPEDITIONS_ENDPOINT + f"{expedition.id}/expedition_members/",
        json={"member_email": member_user.email},
        headers=chief_auth_headers,
    )

    assert response.status_code == 201

    body = response.json()

    return body["id"]


async def accept_invitation(
    expedition_member_id: int,
    client: AsyncClient,
    member_user: User,
):
    member_auth_headers = await get_auth_headers(client, member_user)

    response = await client.patch(
        f"{EXPEDITION_MEMBER_ENDPOINT}{expedition_member_id}/",
        json={"state": InvitationState.CONFIRMED.value},
        headers=member_auth_headers,
    )

    assert response.status_code == 200


async def create_n_members(user_service: UserService, n: int) -> list[User]:
    members: list[User] = []

    for i in range(n):
        member = await user_service.create(
            email=f"member{i + 1}@test.com",
            name=f"member{i+1}",
            role=UserRole.MEMBER,
            password=DEFAULT_PASSWORD,
        )
        members.append(member)

    return members


async def test_chief_can_update_expedition_status(
    client: AsyncClient,
    chief_auth_headers: dict[str, str],
    expedition: Expedition,
    user_service: UserService,
):
    member1, member2 = await create_n_members(user_service, 2)

    expedition_member_id_1 = await invite_member(
        client,
        chief_auth_headers,
        expedition,
        member1,
    )

    expedition_member_id_2 = await invite_member(
        client,
        chief_auth_headers,
        expedition,
        member2,
    )

    await asyncio.gather(
        accept_invitation(expedition_member_id_1, client, member1),
        accept_invitation(expedition_member_id_2, client, member2),
    )

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
        json={
            "status": ExpeditionStatus.READY.value,
        },
        headers=chief_auth_headers,
    )

    assert response.status_code == 204

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
        json={
            "status": ExpeditionStatus.ACTIVE.value,
        },
        headers=chief_auth_headers,
    )

    assert response.status_code == 204

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
        json={
            "status": ExpeditionStatus.FINISHED.value,
        },
        headers=chief_auth_headers,
    )

    assert response.status_code == 204


async def test_expedition_status_rules(
    client: AsyncClient,
    chief_auth_headers: dict[str, str],
    expedition: Expedition,
    user_service: UserService,
):
    # expedition status cannot be changed to DRAFT
    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
        json={
            "status": ExpeditionStatus.DRAFT.value,
        },
        headers=chief_auth_headers,
    )

    assert response.status_code == 400

    # expedition status cannot be changed from DRAFT to ACTIVE or FINISHED

    responses = await asyncio.gather(
        client.patch(
            f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
            json={
                "status": ExpeditionStatus.ACTIVE.value,
            },
            headers=chief_auth_headers,
        ),
        client.patch(
            f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
            json={
                "status": ExpeditionStatus.FINISHED.value,
            },
            headers=chief_auth_headers,
        ),
    )

    assert responses[0].status_code == 400
    assert responses[1].status_code == 400

    # change expedition status to READY

    (member1,) = await create_n_members(user_service, 1)
    expedition_member_1 = await invite_member(
        client, chief_auth_headers, expedition, member1
    )

    await accept_invitation(expedition_member_1, client, member1)

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
        json={
            "status": ExpeditionStatus.READY.value,
        },
        headers=chief_auth_headers,
    )

    assert response.status_code == 204

    # expedition status cannot be changed to FINISHED from READY

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
        json={
            "status": ExpeditionStatus.FINISHED.value,
        },
        headers=chief_auth_headers,
    )

    assert response.status_code == 400

    # expedition status cannot be changed to ACTIVE when
    # less than 2 confirmed members

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
        json={
            "status": ExpeditionStatus.ACTIVE.value,
        },
        headers=chief_auth_headers,
    )

    assert response.status_code == 400

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
        json={
            "status": ExpeditionStatus.ACTIVE.value,
        },
        headers=chief_auth_headers,
    )

    assert response.status_code == 400
    assert (
        response.json()["detail"]
        == "Expedition should have at least 2 confirmed members"
    )


async def test_expedition_with_confirmed_users_than_capacity(
    client: AsyncClient,
    chief_auth_headers: dict[str, str],
    expedition: Expedition,
    user_service: UserService,
):
    member1, member2, member3 = await create_n_members(user_service, 3)

    expedition_member_1, expedition_member_2, expedition_member_3 = (
        await asyncio.gather(
            invite_member(client, chief_auth_headers, expedition, member1),
            invite_member(client, chief_auth_headers, expedition, member2),
            invite_member(client, chief_auth_headers, expedition, member3),
        )
    )

    await asyncio.gather(
        accept_invitation(expedition_member_1, client, member1),
        accept_invitation(expedition_member_2, client, member2),
        accept_invitation(expedition_member_3, client, member3),
    )

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
        json={
            "status": ExpeditionStatus.READY.value,
        },
        headers=chief_auth_headers,
    )

    assert response.status_code == 204

    # cannot be changed to ACTIVE when confirmed > capacity

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
        json={
            "status": ExpeditionStatus.ACTIVE.value,
        },
        headers=chief_auth_headers,
    )

    assert response.status_code == 400
    assert (
        response.json()["detail"]
        == "Expedition have too much confirmed members: 3 and capacity is 2"
    )


async def test_if_confirmed_members_in_active_expedition(
    client: AsyncClient,
    chief_user: User,
    chief_auth_headers: dict[str, str],
    expedition: Expedition,
    user_service: UserService,
    expedition_service: ExpeditionService,
):
    expedition_2 = await expedition_service.create(
        title="Exp 2",
        start_at=datetime.datetime.now(tz=datetime.UTC),
        capacity=2,
        chief=chief_user,
    )

    member_1, member_2 = await create_n_members(user_service, 2)

    (
        expedition_member_1,
        expedition_member_2,
        expedition_2_member_1,
        expedition_2_member_2,
    ) = await asyncio.gather(
        invite_member(client, chief_auth_headers, expedition, member_1),
        invite_member(client, chief_auth_headers, expedition, member_2),
        invite_member(client, chief_auth_headers, expedition_2, member_1),
        invite_member(client, chief_auth_headers, expedition_2, member_2),
    )

    await asyncio.gather(
        accept_invitation(expedition_member_1, client, member_1),
        accept_invitation(expedition_member_2, client, member_2),
        accept_invitation(expedition_2_member_1, client, member_1),
        accept_invitation(expedition_2_member_2, client, member_2),
    )

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
        json={"status": ExpeditionStatus.READY.value},
        headers=chief_auth_headers,
    )

    assert response.status_code == 204

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
        json={"status": ExpeditionStatus.ACTIVE.value},
        headers=chief_auth_headers,
    )

    assert response.status_code == 204

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition_2.id}/",
        json={"status": ExpeditionStatus.READY.value},
        headers=chief_auth_headers,
    )

    assert response.status_code == 204

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition_2.id}/",
        json={"status": ExpeditionStatus.ACTIVE.value},
        headers=chief_auth_headers,
    )

    assert response.status_code == 400
    assert (
        response.json()["detail"]
        == "Some members of the expedition have active one right now"
    )


async def test_cannot_made_two_expeditions_with_members_active_simultaneously(
    client: AsyncClient,
    chief_user: User,
    chief_auth_headers: dict[str, str],
    expedition: Expedition,
    user_service: UserService,
    expedition_service: ExpeditionService,
):
    expedition_2 = await expedition_service.create(
        title="Exp 2",
        start_at=datetime.datetime.now(tz=datetime.UTC),
        capacity=2,
        chief=chief_user,
    )

    member_1, member_2 = await create_n_members(user_service, 2)

    (
        expedition_member_1,
        expedition_member_2,
        expedition_2_member_1,
        expedition_2_member_2,
    ) = await asyncio.gather(
        invite_member(client, chief_auth_headers, expedition, member_1),
        invite_member(client, chief_auth_headers, expedition, member_2),
        invite_member(client, chief_auth_headers, expedition_2, member_1),
        invite_member(client, chief_auth_headers, expedition_2, member_2),
    )

    await asyncio.gather(
        accept_invitation(expedition_member_1, client, member_1),
        accept_invitation(expedition_member_2, client, member_2),
        accept_invitation(expedition_2_member_1, client, member_1),
        accept_invitation(expedition_2_member_2, client, member_2),
    )

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
        json={"status": ExpeditionStatus.READY.value},
        headers=chief_auth_headers,
    )

    assert response.status_code == 204

    response = await client.patch(
        f"{EXPEDITIONS_ENDPOINT}{expedition_2.id}/",
        json={"status": ExpeditionStatus.READY.value},
        headers=chief_auth_headers,
    )

    assert response.status_code == 204

    responses = await asyncio.gather(
        client.patch(
            f"{EXPEDITIONS_ENDPOINT}{expedition.id}/",
            json={"status": ExpeditionStatus.ACTIVE.value},
            headers=chief_auth_headers,
        ),
        client.patch(
            f"{EXPEDITIONS_ENDPOINT}{expedition_2.id}/",
            json={"status": ExpeditionStatus.ACTIVE.value},
            headers=chief_auth_headers,
        ),
    )

    status_codes = [r.status_code for r in responses]

    assert len(status_codes) == 2
    assert 204 in status_codes
    assert 400 in status_codes
