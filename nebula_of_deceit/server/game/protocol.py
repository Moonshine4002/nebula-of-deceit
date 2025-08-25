from typing import Protocol

from .. import base


class GameState(Protocol):
    date: int
    phase: str
    cycle: int

    def __bool__(self) -> bool:
        ...


class Room(Protocol):
    name: str
    connections: list['Room']
    allowed_skills: list[str]
    forbidden_skills: list[str]


class Skill(Protocol):
    name: str
    type: str
    priority: int = 1


class Player(Protocol):
    name: str
    controller: str
    model: str
    life: bool
    seat: int
    role: str
    species: str
    room: Room
    skills: dict[str, Skill]

    async def action(self) -> None:
        ...

    async def verdict(self) -> None:
        ...

    async def speech(self) -> None:
        ...

    async def nominate(self) -> None:
        ...

    async def vote(self) -> None:
        ...

    async def release(self, target: 'Player') -> None:
        ...


class Server(Protocol):
    ...


class Database(Protocol):
    @staticmethod
    async def start() -> int:
        ...

    @staticmethod
    async def log(log_data: base.LogData) -> None:
        ...

    @staticmethod
    async def retrieve(game: int) -> list[base.LogData]:
        ...


class Game(Protocol):
    ROUNDS: int
    RULE: str

    id: int
    server: Server
    database: Database
    state: GameState
    rooms: dict[str, Room]
    players: dict[str, Player]
    quarantiners: list[Player]

    def __init__(self) -> None:
        ...

    def load_mod(self, mod_name: str) -> None:
        ...

    async def loop_action(self) -> None:
        ...

    async def loop_verdict(self) -> None:
        ...

    async def loop_meeting(self) -> None:
        ...

    async def loop(self) -> None:
        ...

    async def loops(self) -> None:
        ...
