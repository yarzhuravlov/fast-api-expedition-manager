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
from app.core.database import get_db, get_session_factory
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


async def _create_test_db_if_not_exists() -> None:
    root_url = TEST_DATABASE_URL.rsplit("/", 1)[0] + "/postgres"
    root_engine = create_async_engine(root_url, isolation_level="AUTOCOMMIT")
    db_name = settings.TEST_DB_NAME

    async with root_engine.connect() as conn:
        exists = await conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": db_name},
        )
        if not exists:
            await conn.execute(text(f'CREATE DATABASE "{db_name}"'))

    await root_engine.dispose()


@pytest_asyncio.fixture(scope="session", autouse=True, loop_scope="session")
async def setup_db(engine: AsyncEngine) -> AsyncGenerator[None, None]:
    await _create_test_db_if_not_exists()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture(scope="session", autouse=True, loop_scope="session")
async def override_db(
    setup_db, session_factory: async_sessionmaker[AsyncSession]
):
    async def test_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    def test_get_session_factory():
        return session_factory

    app.dependency_overrides[get_db] = test_get_db
    app.dependency_overrides[get_session_factory] = test_get_session_factory
    yield
    app.dependency_overrides.clear()


@pytest_asyncio.fixture(autouse=True, loop_scope="function")
async def clean_db(engine: AsyncEngine) -> AsyncGenerator[None, None]:
    yield
    async with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())


@pytest_asyncio.fixture(loop_scope="function")
async def db_session(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession, None]:
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture(loop_scope="function")
async def client() -> AsyncGenerator[AsyncClient, None]:
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac


@pytest.fixture
def user_service(db_session: AsyncSession) -> UserService:
    return UserService(UserRepository(db=db_session))


@pytest.fixture
def expedition_service(db_session: AsyncSession) -> ExpeditionService:
    return ExpeditionService(
        ExpeditionRepository(db_session),
        ExpeditionMemberRepository(db_session),
        UserRepository(db=db_session),
    )


@pytest.fixture
def expedition_member_service(
    db_session: AsyncSession,
) -> ExpeditionMemberService:
    return ExpeditionMemberService(
        ExpeditionMemberRepository(db_session),
        ExpeditionRepository(db_session),
    )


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
