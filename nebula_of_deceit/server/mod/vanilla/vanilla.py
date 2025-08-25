import asyncio
from dataclasses import dataclass, field
import functools
import itertools
import random
import typing

from ... import ai
from ... import base
from ....common import io
from ...game import protocol

mod_name = 'Vanilla'


class Utils:
    @staticmethod
    def clamp(value: float, min_value: float, max_value: float) -> float:
        return max(min(value, max_value), min_value)


class Game(typing.Protocol):
    ROUNDS: int
    RULE: str

    id: int
    server: protocol.Server
    database: protocol.Database

    state: 'GameState'
    rooms: dict[str, 'Room']
    players: dict[str, 'Player']
    quarantiners: list['Player']


@dataclass
class Progress:
    value: float = 0.0
    max: float = 1.0
    min: float = 0.0

    def alter(self, num: float) -> None:
        self.value = Utils.clamp(self.value + num, self.min, self.max)


@dataclass
class GameState:
    game: Game
    date: int = 1
    phase: str = 'action'
    cycle: int = 1
    rp: Progress = field(default_factory=lambda: Progress(0.5))
    pp: Progress = field(default_factory=Progress)

    def __bool__(self) -> bool:
        if self.rp.value == 0.0:
            return True
        if self.pp.value == 1.0 and self.rp.value > 0.5:
            return True
        return False


@dataclass
class Room:
    game: Game
    name: str
    connections: list['Room'] = field(default_factory=list)
    allowed_skills: list[str] = field(default_factory=list)
    forbidden_skills: list[str] = field(default_factory=list)


@dataclass
class AP:
    value: int = 2
    max: int = 3
    add: int = 2

    def refresh(self) -> None:
        self.value = min(self.value + self.add, self.max)

    def consume(self, num: int) -> None:
        self.value = max(self.value - num, 0)


class Player:
    IDLE: io.OutputSkill = io.OutputAction(type='action', skill='', reason='')

    def __init__(self, game: Game, role: str, species: str, room: Room, skills: dict[str, 'Skill']):
        self.game = game
        self.role = role
        self.species = species
        self.room = room
        self.skills = skills

        self.name = ''
        self.controller = 'ai'
        self.model = 'deepseek-chat'
        self.seat = 0

        self.life = True
        self.ap: AP = AP()
        self.output: io.OutputSkill = self.IDLE

    def random(self, input_skills: list[io.InputSkill]) -> None:
        input_ = random.choice(input_skills)
        if isinstance(input_, io.InputAction):
            self.output = io.OutputAction(type=input_.type, skill=input_.skill, reason='')
        elif isinstance(input_, io.InputDialogue):
            self.output = io.OutputDialogue(type=input_.type, skill=input_.skill, dialogue='', reason='')
        elif isinstance(input_, io.InputSeat):
            self.output = io.OutputSeat(type=input_.type, skill=input_.skill, seat=random.choice(input_.seats), reason='')
        elif isinstance(input_, io.InputWord):
            self.output = io.OutputWord(type=input_.type, skill=input_.skill, word=random.choice(input_.words), reason='')
        elif isinstance(input_, io.InputSeatWord):
            self.output = io.OutputSeatWord(
                type=input_.type, skill=input_.skill, seat=random.choice(input_.seats), word=random.choice(input_.words), reason=''
            )
        else:
            assert 0, 'Unknown InputSkill'

    async def filtered_log(self) -> str:
        retrieved = await self.game.database.retrieve(self.game.id)
        logs: list[str] = []
        for log_data in retrieved:
            match log_data.audience:
                case 'private':
                    continue
                case 'room':
                    continue
                case 'public':
                    pass
            logs.append(str(log_data))
        return '\n'.join(logs)

    async def get_input(self, skills: list['Skill']) -> None:
        input_skills = [skill.input(self) for skill in skills]
        match self.controller:
            case 'random':
                self.random(input_skills)
            case 'ai':
                log = await self.filtered_log()
                player = typing.cast(protocol.Player, self)
                game = typing.cast(protocol.Game, self.game)
                input_ = ai.get_input(input_skills, self.game.RULE, player, game, log)
                self.output = (await ai.ai(input_)).output
            case _:
                ...

    async def action(self) -> None:
        skills = [skill for skill in self.skills.values() if skill.available(self)]
        await self.get_input(skills)
        skill = self.skills[self.output.skill]
        await skill.action(self)

    async def verdict(self) -> None:
        skill = self.skills[self.output.skill]
        skill_priority = skill.priority
        players = self.game.players
        while any(player.skills[player.output.skill].priority < skill_priority for player in players.values() if player.output != player.IDLE):
            await asyncio.sleep(1)
        await skill.verdict(self)
        log_data = base.LogData(
            self.game.id,
            self.name,
            self.game.state.date,
            self.game.state.phase,
            self.game.state.cycle,
            skill.audience,
            skill.type,
            skill.name,
            comment=self.output.reason,
        )
        if isinstance(self.output, io.OutputAction):
            pass
        elif isinstance(self.output, io.OutputDialogue):
            log_data.dialogue = self.output.dialogue
        elif isinstance(self.output, io.OutputSeat):
            log_data.seat = self.output.seat
        elif isinstance(self.output, io.OutputWord):
            log_data.word = self.output.word
        elif isinstance(self.output, io.OutputSeatWord):
            log_data.seat = self.output.seat
            log_data.word = self.output.word
        else:
            assert 0, 'Unknown OutputSkill'
        await self.game.database.log(log_data)
        self.output = self.IDLE

    async def speech(self) -> None:
        ...

    async def nominate(self) -> None:
        ...

    async def vote(self) -> None:
        ...

    async def release(self, player: 'Player') -> None:
        ...


@dataclass
class Skill:
    game: Game
    name: str
    audience: str
    type: str
    priority: int = 1
    consume: int = 1

    def seats(self, source: Player) -> list[int]:
        assert 0, 'Not Implemented'

    def words(self, source: Player) -> list[str]:
        assert 0, 'Not Implemented'

    def input(self, source: Player) -> io.InputSkill:
        match self.type:
            case 'action':
                return io.InputAction(type=self.type, skill=self.name)
            case 'dialogue':
                return io.InputDialogue(type=self.type, skill=self.name)
            case 'seat':
                return io.InputSeat(type=self.type, skill=self.name, seats=self.seats(source))
            case 'word':
                return io.InputWord(type=self.type, skill=self.name, words=self.words(source))
            case 'seat_word_pair':
                return io.InputSeatWord(type=self.type, skill=self.name, seats=self.seats(source), words=self.words(source))
            case 'passive':
                assert 0, 'Passive type is not allowed'
            case _:
                assert 0, 'Unknown type'

    def available(self, source: Player) -> bool:
        if self.consume > source.ap.value:
            return False
        return True

    async def action(self, source: Player) -> None:
        source.ap.consume(self.consume)
        print(f'{source.name} uses {self.name}')

    async def verdict(self, source: Player) -> None:
        print(f'{source.name} uses {self.name}')

    async def speech(self, source: Player) -> None:
        ...

    async def nominate(self, source: Player) -> None:
        ...

    async def vote(self, source: Player) -> None:
        ...

    async def release(self, target: Player) -> None:
        ...


class GeneralSkill(Skill):
    def available(self, source: Player) -> bool:
        if self.name in source.room.forbidden_skills:
            return False
        return super().available(source)


class SpecialSkill(Skill):
    def available(self, source: Player) -> bool:
        if self.name not in source.room.allowed_skills:
            return False
        return super().available(source)


class PassiveSkill(Skill):
    def available(self, source: Player) -> bool:
        return False


@dataclass
class Rest(GeneralSkill):
    name: str = 'rest'
    audience: str = 'private'
    type: str = 'action'
    priority: int = 1
    consume: int = 0


@dataclass
class Move(GeneralSkill):
    name: str = 'move'
    audience: str = 'private'
    type: str = 'word'
    priority: int = 2
    consume: int = 1

    def words(self: Skill, source: Player) -> list[str]:
        return [room.name for room in source.room.connections]

    async def verdict(self: Skill, source: Player) -> None:
        assert isinstance(source.output, io.OutputWord)
        source.room = self.game.rooms[source.output.word]


@dataclass
class Broadcast(GeneralSkill):
    name: str = 'broadcast'
    audience: str = 'room'
    type: str = 'dialogue'
    priority: int = 1
    consume: int = 0

    async def verdict(self: Skill, source: Player) -> None:
        print('Placeholder')


@dataclass
class Whisper(GeneralSkill):
    name: str = 'whisper'
    audience: str = 'private'
    type: str = 'dialogue'
    priority: int = 1
    consume: int = 1

    async def verdict(self: Skill, source: Player) -> None:
        print('Placeholder')


@dataclass
class Boost(GeneralSkill):
    name: str = 'boost'
    audience: str = 'private'
    type: str = 'action'
    priority: int = 1
    consume: int = 1

    async def verdict(self: Skill, source: Player) -> None:
        if source.room.name == 'engine':
            self.game.state.rp.alter(0.05)
        elif source.room.name == 'lab':
            if self.game.state.rp.value > 0.5:
                self.game.state.pp.alter(0.05)
                return
            print('Placeholder')


@dataclass
class Sabotage(GeneralSkill):
    name: str = 'sabotage'
    audience: str = 'private'
    type: str = 'word'
    priority: int = 1
    consume: int = 1

    def words(self: Skill, source: Player) -> list[str]:
        return [room.name for room in source.room.connections]

    async def verdict(self: Skill, source: Player) -> None:
        ...


@dataclass
class Escape(GeneralSkill):
    name: str = 'escape'
    audience: str = 'public'
    type: str = 'action'
    priority: int = 3
    consume: int = 1

    async def verdict(self: Skill, source: Player) -> None:
        ...


@dataclass
class FinalCommand(SpecialSkill):
    name: str = 'final_command'
    audience: str = 'public'
    type: str = 'seat'
    priority: int = 1
    consume: int = 1

    def seats(self: Skill, source: Player) -> list[int]:
        return [0]

    async def verdict(self: Skill, source: Player) -> None:
        ...


@dataclass
class Repair(SpecialSkill):
    name: str = 'repair'
    audience: str = 'private'
    type: str = 'action'
    priority: int = 1
    consume: int = 1

    async def verdict(self: Skill, source: Player) -> None:
        ...


@dataclass
class Program(SpecialSkill):
    name: str = 'program'
    audience: str = 'private'
    type: str = 'action'
    priority: int = 1
    consume: int = 1

    async def verdict(self: Skill, source: Player) -> None:
        ...


@dataclass
class Inspect(SpecialSkill):
    name: str = 'inspect'
    audience: str = 'private'
    type: str = 'seat'
    priority: int = 1
    consume: int = 1

    def seats(self: Skill, source: Player) -> list[int]:
        return [0]

    async def verdict(self: Skill, source: Player) -> None:
        ...


@dataclass
class Purge(SpecialSkill):
    name: str = 'purge'
    audience: str = 'private'
    type: str = 'seat'
    priority: int = 1
    consume: int = 1

    def seats(self: Skill, source: Player) -> list[int]:
        return [0]

    async def verdict(self: Skill, source: Player) -> None:
        ...


@dataclass
class Announce(SpecialSkill):
    name: str = 'announce'
    audience: str = 'public'
    type: str = 'dialogue'
    priority: int = 1
    consume: int = 1

    async def verdict(self: Skill, source: Player) -> None:
        ...


@dataclass
class Assimilate(SpecialSkill):
    name: str = 'assimilate'
    audience: str = 'private'
    type: str = 'action'
    priority: int = 3
    consume: int = 1

    async def verdict(self: Skill, source: Player) -> None:
        ...


@dataclass
class Falsify(SpecialSkill):
    name: str = 'falsify'
    audience: str = 'private'
    type: str = 'seat_word_pair'
    priority: int = 1
    consume: int = 1

    def seats(self: Skill, source: Player) -> list[int]:
        return [0]

    async def verdict(self: Skill, source: Player) -> None:
        ...


@dataclass
class Overload(SpecialSkill):
    name: str = 'overload'
    audience: str = 'private'
    type: str = 'word'
    priority: int = 1
    consume: int = 1

    def words(self: Skill, source: Player) -> list[str]:
        return [room.name for room in source.room.connections]

    async def verdict(self: Skill, source: Player) -> None:
        ...


@dataclass
class Lockdown(SpecialSkill):
    name: str = 'lockdown'
    audience: str = 'public'
    type: str = 'seat_word_pair'
    priority: int = 1
    consume: int = 1

    def seats(self: Skill, source: Player) -> list[int]:
        return [0]

    async def verdict(self: Skill, source: Player) -> None:
        ...


@dataclass
class Awareness(PassiveSkill):
    name: str = 'awareness'
    audience: str = 'private'
    type: str = 'passive'
    priority: int = 1
    consume: int = 1


@dataclass
class Firewall(PassiveSkill):
    name: str = 'firewall'
    audience: str = 'private'
    type: str = 'passive'
    priority: int = 1
    consume: int = 1


@dataclass
class Immune(PassiveSkill):
    name: str = 'immune'
    audience: str = 'private'
    type: str = 'passive'
    priority: int = 1
    consume: int = 1


@dataclass
class LayLow(PassiveSkill):
    name: str = 'lay_low'
    audience: str = 'public'
    type: str = 'passive'
    priority: int = 1
    consume: int = 1


@dataclass
class LastConfession(PassiveSkill):
    name: str = 'last_confession'
    audience: str = 'public'
    type: str = 'passive'
    priority: int = 1
    consume: int = 1


def load_mod(game: Game) -> None:
    dorms = Room(game, 'dorms', [], ['final_command', 'lockdown'], ['boost', 'sabotage', 'escape'])
    command = Room(
        game, 'command', [dorms], ['final_command', 'lockdown', 'assimilate', 'falsify', 'overload', 'inspect', 'announce'], ['broadcast', 'boost', 'escape']
    )
    lab = Room(game, 'lab', [command], ['final_command', 'lockdown', 'assimilate', 'falsify', 'overload', 'program'], ['broadcast', 'escape'])
    medbay = Room(game, 'medbay', [command], ['final_command', 'lockdown', 'assimilate', 'falsify', 'overload', 'purge'], ['broadcast', 'boost', 'escape'])
    engine = Room(game, 'engine', [lab], ['final_command', 'lockdown', 'assimilate', 'falsify', 'overload', 'repair'], ['broadcast'])
    vents = Room(game, 'vents', [command, lab, medbay, engine])
    rooms: dict[str, Room] = {'dorms': dorms, 'command': command, 'lab': lab, 'medbay': medbay, 'engine': engine, 'vents': vents}
    for room1, room2 in itertools.product(rooms.values(), rooms.values()):
        if room1 in room2.connections and room2 not in room1.connections:
            room1.connections.append(room2)

    def general_skills() -> dict[str, Skill]:
        return {
            'rest': Rest(game),
            'move': Move(game),
            'broadcast': Broadcast(game),
            'whisper': Whisper(game),
            'boost': Boost(game),
            'sabotage': Sabotage(game),
            'escape': Escape(game),
        }

    captain = Player(game, 'captain', 'human', dorms, general_skills() | {'final_command': FinalCommand(game)})
    captain.skills.pop('escape')
    engineer = Player(game, 'engineer', 'human', dorms, general_skills() | {'repair': Repair(game)})
    scientist = Player(game, 'scientist', 'human', dorms, general_skills() | {'program': Program(game)})
    supervisor = Player(game, 'supervisor', 'human', dorms, general_skills() | {'inspect': Inspect(game)})
    medic = Player(game, 'medic', 'human', dorms, general_skills() | {'purge': Purge(game)})
    operator = Player(game, 'operator', 'human', dorms, general_skills() | {'announce': Announce(game)})
    source = Player(game, 'source', 'symbiont', dorms, general_skills() | {'assimilate': Assimilate(game)})
    deceiver = Player(game, 'deceiver', 'symbiont', dorms, general_skills() | {'falsify': Falsify(game)})
    saboteur = Player(game, 'saboteur', 'symbiont', dorms, general_skills() | {'overload': Overload(game)})
    ai = Player(
        game,
        'ai',
        'ai',
        dorms,
        general_skills() | {'lockdown': Lockdown(game), 'awareness': Awareness(game), 'firewall': Firewall(game), 'immune': Immune(game)},
    )
    survivor = Player(game, 'survivor', 'human', dorms, general_skills() | {'lay_low': LayLow(game)})
    redeemer = Player(game, 'redeemer', 'human', dorms, general_skills() | {'last_confession': LastConfession(game)})

    players: dict[str, Player] = {
        'captain': captain,
        'engineer': engineer,
        'scientist': scientist,
        'supervisor': supervisor,
        'medic': medic,
        'operator': operator,
        'source': source,
        'deceiver': deceiver,
        'saboteur': saboteur,
        'ai': ai,
        'survivor': survivor,
        'redeemer': redeemer,
    }

    game_state = GameState(game)
    game.state = game_state
    game.rooms = rooms
    game.players = players
    game.quarantiners = []
