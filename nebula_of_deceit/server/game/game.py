import asyncio
import importlib
import random

from . import protocol


class Game:
    ROUNDS = 4
    RULE: str

    state: protocol.GameState
    rooms: dict[str, protocol.Room]
    players: dict[str, protocol.Player]
    quarantiners: list[protocol.Player]

    def __init__(self, server: protocol.Server, database: protocol.Database) -> None:
        self.id = 0
        self.server = server
        self.database = database

    async def load(self) -> None:
        self.load_mod('vanilla')
        players = list(self.players.values())
        random.shuffle(players)
        for seat, player in enumerate(players, 1):
            player.seat = seat
        self.id = await self.database.start()

    def load_mod(self, mod_name: str) -> None:
        mod = importlib.import_module(f'..mod.{mod_name}', __package__)
        mod.load_mod(self)
        self.RULE = mod.RULE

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
