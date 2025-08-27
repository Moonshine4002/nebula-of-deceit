import asyncio

from .core.database import Database
from .core.game import Game
from .base.server import Server


async def main() -> None:
    server = Server()
    await server.init(Database)
    await server.add_game(Game)
    await server.gather()


def run() -> None:
    asyncio.run(main())
