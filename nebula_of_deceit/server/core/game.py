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
        self.id = await self.database.game_insert(self.MOD)
        for name, player in self.players.items():
            await self.database.role_insert(self.id, name, player.role)

    async def load_mod(self, mod_name: str) -> None:
        mod = importlib.import_module(f'..mod.{mod_name}', __package__)
        self.RULE = mod.RULE
        self.USERS = mod.USERS
        self.ROUNDS = mod.ROUNDS
        names: list[str] = config['database']['names']
        users: list[str] = []
        while len(users) < self.USERS:
            name = random.choice(names)
            await self.database.user_insert(name, '', '')
            users.append(name)
            names.remove(name)
        mod.load_mod(self, users)

    async def verdict(self) -> None:
        coros = [player.verdict() for player in self.players.values()]
        await asyncio.gather(*coros)

    async def action(self) -> None:
        coros = [player.action() for player in self.players.values()]
        await asyncio.gather(*coros)
        await self.verdict()

    async def speech(self) -> None:
        coros = [player.speech() for player in self.players.values()]
        await asyncio.gather(*coros)
        await self.verdict()

    async def nominate(self) -> None:
        coros = [player.nominate() for player in self.players.values()]
        await asyncio.gather(*coros)
        await self.verdict()

    async def vote(self) -> None:
        coros = [player.vote() for player in self.players.values()]
        await asyncio.gather(*coros)
        await self.verdict()

    async def release(self) -> None:
        for target in self.quarantiners:
            coros = [source.release(target) for source in self.players.values()]
            await asyncio.gather(*coros)
            await self.verdict()

    def settlement(self) -> None:
        for player in self.players.values():
            player.settlement()

    async def phase(self) -> None:
        match self.state.phase:
            case 'action':
                await self.action()
                self.state.cycle += 1
                if self.state.cycle > self.ROUNDS:
                    self.state.cycle = 1
                    self.state.phase = 'speech'
            case 'speech':
                await self.speech()
                self.state.phase = 'nominate'
            case 'nominate':
                await self.nominate()
                self.state.phase = 'vote'
            case 'vote':
                await self.vote()
                self.state.phase = 'release'
            case 'release':
                await self.release()

    async def loop(self) -> None:
        while True:
            await self.phase()
            if self.state:
                break
            elif self.phase == 'release':
                self.settlement()
                self.phase == 'action'
                self.state.date += 1
                await self.database.game_update_time(self.id, self.state.date, self.state.phase, self.state.cycle)
                break

    async def loops(self) -> None:
        while not self.state:
            await self.loop()
        await self.database.game_update_finish(self.id)
