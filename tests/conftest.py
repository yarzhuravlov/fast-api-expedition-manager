from typing import AsyncGenerator

import pytest
from httpx import AsyncClient, ASGITransport
import pytest_asyncio
from sqlalchemy import NullPool, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings
from app.core.database import get_db
from app.app import app
from app.models.base import Base
from app.models.user import User, UserRole
from app.repos.expedition_member_repository import ExpeditionMemberRepository
from app.repos.expedition_repository import ExpeditionRepository
from app.repos.user_repository import UserRepository
from app.services.expedition_member_service import ExpeditionMemberService
from app.services.expedition_service import ExpeditionService
from app.services.user_service import UserService

TEST_DATABASE_URL = settings.TEST_DATABASE_URL


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def engine() -> AsyncGenerator[AsyncEngine, None]:
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        poolclass=NullPool,
    )
    yield engine
    await engine.dispose()


@pytest.fixture(scope="session")
def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def create_test_db():
    root_url = TEST_DATABASE_URL.rsplit("/", 1)[0] + "/postgres"
    root_engine = create_async_engine(root_url, isolation_level="AUTOCOMMIT")

    db_name = settings.TEST_DB_NAME

    async with root_engine.connect() as conn:
        result = await conn.execute(
            text(f"SELECT 1 FROM pg_database WHERE datname = '{db_name}'")
        )
        exists = result.scalar()
        if not exists:
            await conn.execute(text(f"CREATE DATABASE {db_name}"))

    await root_engine.dispose()


@pytest_asyncio.fixture(scope="session", autouse=True, loop_scope="session")
async def setup_db(engine: AsyncEngine):
    await create_test_db()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield

    await engine.dispose()

    temp_engine = create_async_engine(TEST_DATABASE_URL)
    async with temp_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await temp_engine.dispose()


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(
    engine: AsyncEngine,
) -> AsyncGenerator[AsyncSession, None]:
    async with engine.connect() as conn:
        async with conn.begin() as transaction:
            async with AsyncSession(
                bind=conn, expire_on_commit=False
            ) as session:
                yield session

                await transaction.rollback()


@pytest.fixture
async def client(
    db_session: AsyncSession,
) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture
def user_service(db_session: AsyncSession) -> UserService:
    user_repo = UserRepository(db=db_session)
    return UserService(user_repo=user_repo)


@pytest.fixture
def expedition_service(db_session: AsyncSession):
    expedition_repo = ExpeditionRepository(db_session)
    expedition_member_repo = ExpeditionMemberRepository(db_session)

    return ExpeditionService(
        expedition_repo,
        expedition_member_repo,
    )


@pytest.fixture
def expedition_member_service(db_session: AsyncSession):
    expedition_member_repo = ExpeditionMemberRepository(db_session)
    return ExpeditionMemberService(expedition_member_repo)


DEFAULT_PASSWORD = "password123"


@pytest.fixture
async def chief_user(user_service: UserService) -> User:
    return await user_service.create(
        email="chief@test.com",
        name="Chief User",
        role=UserRole.CHIEF,
        password=DEFAULT_PASSWORD,
    )


@pytest.fixture
async def member_user(user_service: UserService) -> User:
    return await user_service.create(
        email="member@test.com",
        name="Member User",
        role=UserRole.MEMBER,
        password=DEFAULT_PASSWORD,
    )


async def get_auth_headers(
    client: AsyncClient, user: User, password: str | None = None
) -> dict[str, str]:
    response = await client.post(
        "/v1/auth/login",
        data={
            "username": user.email,
            "password": password or DEFAULT_PASSWORD,
        },
    )
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def chief_auth_headers(
    client: AsyncClient, chief_user: User
) -> dict[str, str]:
    return await get_auth_headers(client, chief_user)


@pytest.fixture
async def member_auth_headers(
    client: AsyncClient,
    member_user: User,
) -> dict[str, str]:
    return await get_auth_headers(client, member_user)
