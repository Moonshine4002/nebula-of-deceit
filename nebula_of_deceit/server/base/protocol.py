from typing import Protocol, TypeVar


class Server(Protocol):
    def __init__(self) -> None:
        ...

    async def init(self, Database: type['Database']) -> None:
        ...

    async def add_game(self, Game: type['Game']) -> None:
        ...

    async def gather(self) -> None:
        ...


class Database(Protocol):
    def __init__(self) -> None:
        ...

    @staticmethod
    async def init() -> None:
        ...


TS = TypeVar('TS', bound=Server)
TD = TypeVar('TD', bound=Database)


class Game(Protocol[TS, TD]):
    id: int
    server: TS
    database: TD

    def __init__(self) -> None:
        ...

    async def init(self, server: TS, database: TD) -> None:
        ...

    async def loops(self) -> None:
        ...
