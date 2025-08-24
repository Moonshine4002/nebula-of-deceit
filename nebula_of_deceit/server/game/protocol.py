from typing import Protocol


class GameState(Protocol):
    def __bool__(self) -> bool:
        ...


class Room(Protocol):
    name: str
    connections: list['Room']
    allowed_skills: list[str]
    forbidden_skills: list[str]
    passive_skills: list[str]


class Player(Protocol):
    name: str
    room: Room
    general_skills: list[str]
    special_skills: list[str]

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


class Game(Protocol):
    ROUNDS: int
    RULE: str

    state: GameState
    rooms: list[Room]
    players: list[Player]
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
