from typing import Generic

from .protocol import TS, TD


class Game(Generic[TS, TD]):
    id: int
    server: TS
    database: TD

    async def init(self, server: TS, database: TD) -> None:
        self.server = server
        self.database = database

    async def loops(self) -> None:
        ...
