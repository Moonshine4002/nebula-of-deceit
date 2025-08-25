import asyncio

from .game.game import Game
from .database import Database


class Server:
    def __init__(self) -> None:
        self.games: list[Game] = []
        self.database = Database()
        self.tasks: list[asyncio.Task] = []

    async def init(self) -> None:
        await self.database.init_db()

    async def add_game(self) -> None:
        game = Game(self, self.database)
        self.games.append(game)
        await game.load()
        self.tasks.append(asyncio.create_task(game.loops()))

    async def wait(self) -> None:
        await asyncio.gather(*self.tasks)


async def main() -> None:
    server = Server()
    await server.init()
    await server.add_game()
    await server.wait()


def run() -> None:
    asyncio.run(main())
