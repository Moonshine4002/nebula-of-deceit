import asyncio
import importlib
from typing import Generic
import random

from .protocol import TServer, TDatabase, TState, TRoom, TSkill, TPlayer
from ..base import game
from ...common.config import config


class Game(game.Game[TServer, TDatabase], Generic[TServer, TDatabase, TState, TRoom, TSkill, TPlayer]):
    server: TServer
    database: TDatabase

    MOD = 'vanilla'
    RULE: str
    USERS: int
    ROUNDS: int

    state: TState
    rooms: dict[str, TRoom]
    skills: dict[str, TSkill]
    players: dict[str, TPlayer]
    quarantiners: list[str]

    async def init(self, server: TServer, database: TDatabase) -> None:
        await super().init(server, database)
        await self.load_mod(self.MOD)
        players = list(self.players.values())
        random.shuffle(players)
        for seat, player in enumerate(players, 1):
            player.seat = seat
        self.id = await self.database.game_insert(self.MOD)

    async def load_mod(self, mod_name: str) -> None:
        mod = importlib.import_module(f'..mod.{mod_name}', __package__)
        self.RULE = mod.RULE
        self.USERS = mod.USERS
        self.ROUNDS = mod.ROUNDS
        names: list[str] = config['database']['names']
        users: list[str] = []
        while len(users) < self.USERS:
            name = random.choice(names)
            if await self.database.user_insert(name, '', ''):
                users.append(name)
            else:
                names.remove(name)
        mod.load_mod(self, users)

    async def loop_action(self) -> None:
        coros = [player.action() for player in self.players.values()]
        await asyncio.gather(*coros)

    async def loop_verdict(self) -> None:
        coros = [player.verdict() for player in self.players.values()]
        await asyncio.gather(*coros)

    async def loop_meeting(self) -> None:
        coros = [player.speech() for player in self.players.values()]
        await asyncio.gather(*coros)
        coros = [player.nominate() for player in self.players.values()]
        await asyncio.gather(*coros)
        coros = [player.vote() for player in self.players.values()]
        await asyncio.gather(*coros)
        for target in self.quarantiners:
            coros = [source.release(target) for source in self.players.values()]
            await asyncio.gather(*coros)

    async def loop(self) -> None:
        for i in range(self.ROUNDS):
            await self.loop_action()
            await self.loop_verdict()
        await self.loop_meeting()

    async def loops(self) -> None:
        while not self.state:
            await self.loop()
