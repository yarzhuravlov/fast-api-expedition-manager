import asyncio
import json

import websockets
import httpx
import typer


cli = typer.Typer()


async def _listen(email: str, password: str, base_url: str):
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{base_url}/v1/auth/login",
            data={"username": email, "password": password},
        )
        token = response.json()["access_token"]

    typer.echo(f"Authenticated as {email}, connection to WebSocket...")

    async with websockets.connect(
        f"{base_url.replace('http', 'ws')}/v1/ws/"
    ) as ws:
        await ws.send(json.dumps({"token": token}))

        async for message in ws:
            data = json.loads(message)
            typer.echo(
                f"[{data['event']}] {json.dumps(data['data'], indent=2)}"
            )


@cli.command()
def listen(
    email: str = typer.Option(..., prompt=True),
    password: str = typer.Option(..., prompt=True, hide_input=True),
    base_url: str = typer.Option("http://localhost:8000"),
):
    asyncio.run(_listen(email, password, base_url))


if __name__ == "__main__":
    cli()
