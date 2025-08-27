import asyncio

from .protocol import Database, Game


class Server:
    def __init__(self) -> None:
        self.games: dict[int, Game] = {}
        self.tasks: list[asyncio.Task] = []

    async def init(self, Database: type[Database]) -> None:
        self.database = Database()
        await self.database.init()

    async def add_game(self, Game: type[Game]) -> None:
        game = Game()
        await game.init(self, self.database)
        assert game.id not in self.games, 'ID exists'
        self.games[game.id] = game
        self.tasks.append(asyncio.create_task(game.loops()))

    async def gather(self) -> None:
        self.tasks = [task for task in self.tasks if not task.done()]
        await asyncio.gather(*self.tasks)
