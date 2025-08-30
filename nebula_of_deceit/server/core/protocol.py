from typing import Protocol, TypeAlias, TypeVar

from aiosqlite import Row

from ..base import protocol


class State(Protocol):
    date: int
    phase: str
    cycle: int

    def __bool__(self) -> bool:
        ...

    def wake(self) -> None:
        ...

    def sleep(self) -> None:
        ...


class Room(Protocol):
    name: str
    connections: list[str]
    allowed_skills: list[str]
    forbidden_skills: list[str]


class Skill(Protocol):
    name: str
    kind: str
    priority: int = 1


class Player(Protocol):
    name: str
    controller: str
    model: str
    life: bool
    species: str
    role: str
    room: str
    skills: list[str]

    def get_info(self) -> str:
        ...

    def get_log(self) -> str:
        ...

    def available(self) -> bool:
        ...

    async def verdict(self) -> None:
        ...

    async def action(self) -> None:
        ...

    async def speech(self) -> None:
        ...

    async def nominate(self) -> None:
        ...

    async def vote(self) -> None:
        ...

    async def release(self, target: str) -> None:
        ...


class Server(protocol.Server, Protocol):
    ...


class Database(protocol.Database, Protocol):
    @staticmethod
    async def user_insert(name: str, password: str, model: str) -> bool:
        ...

    @staticmethod
    async def user_delete(name: str) -> None:
        ...

    @staticmethod
    async def user_select(name: str) -> Row | None:
        ...

    @staticmethod
    async def user_update_start(name: str) -> None:
        ...

    @staticmethod
    async def user_update_finish(name: str, score: int) -> None:
        ...

    @staticmethod
    async def game_insert(mod: str) -> int:
        ...

    @staticmethod
    async def game_update_time(game: int, date: int, phase: str, cycle: int) -> None:
        ...

    @staticmethod
    async def game_update_finish(game: int) -> None:
        ...

    @staticmethod
    async def role_insert(game: int, user: str, role: str) -> None:
        ...

    @staticmethod
    async def role_select(game: int) -> list[Row]:
        ...

    @staticmethod
    async def log_insert(log_data: dict) -> None:
        ...

    @staticmethod
    async def log_select(game: int) -> list[Row]:
        ...


TState = TypeVar('TState', bound=State)
TRoom = TypeVar('TRoom', bound=Room)
TSkill = TypeVar('TSkill', bound=Skill)
TPlayer = TypeVar('TPlayer', bound=Player)
TServer = TypeVar('TServer', bound=Server)
TDatabase = TypeVar('TDatabase', bound=Database)


class Game(protocol.Game[TServer, TDatabase], Protocol[TServer, TDatabase, TState, TRoom, TSkill, TPlayer]):
    server: TServer
    database: TDatabase

    MOD: str
    RULE: str
    USERS: int
    ROUNDS: int

    state: TState
    rooms: dict[str, TRoom]
    skills: dict[str, TSkill]
    players: dict[str, TPlayer]
    quarantiners: list[str]

    async def init(self, server: TServer, database: TDatabase) -> None:
        ...

    def load_mod(self, mod_name: str) -> None:
        ...

    async def loop(self) -> None:
        ...


CoreGame: TypeAlias = Game[Server, Database, State, Room, Skill, Player]
