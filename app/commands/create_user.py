import asyncio
from typing import Annotated

import typer

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password
from app.models.user import User, UserRole

cli = typer.Typer()


@cli.command()
def create_user(
    email: Annotated[str, typer.Option(..., prompt=True)],
    role: Annotated[UserRole, typer.Option(..., prompt=True)],
    password: Annotated[
        str, typer.Option(..., prompt=True, hide_input=True, confirmation_prompt=True)
    ],
):
    asyncio.run(_create_user(email, role, password))


async def _create_user(email: str, role: UserRole, password: str):
    user = User(
        email=email,
        name=email.split("@")[0],
        role=role,
        hashed_password=hash_password(password),
    )

    async with AsyncSessionLocal() as session:
        session.add(user)

        try:
            await session.commit()
            typer.echo(typer.style(f"User {email} created", fg=typer.colors.GREEN))
        except Exception as e: # noqa: BLE001
            await session.rollback()
            typer.echo(
                typer.style(f"Something went wrong\n {e!s}", fg=typer.colors.RED)
            )
            raise typer.Exit(code=1)


if __name__ == "__main__":
    cli()
