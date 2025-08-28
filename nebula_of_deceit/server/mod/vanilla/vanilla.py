import asyncio
from collections.abc import Callable
from dataclasses import dataclass
import random
from typing import Any, TypeAlias

from ....common import io
from ....common.log import log
from ...core import ai
from ...core.protocol import Game, Server, Database


MOD = 'Vanilla'
USERS = 12
ROUNDS = 4
AP_START = 2
AP_MAX = 3
AP_ADD = 2


@dataclass
class LogData:
    game: int
    user: str
    date: int
    phase: str
    cycle: int
    skill: str
    data: str
    comment: str


class Utils:
    @staticmethod
    def clamp(value: float, min_value: float, max_value: float) -> float:
        return max(min(value, max_value), min_value)


@dataclass
class Progress:
    state: 'State'
    value: float = 0.0
    max: float = 1.0
    min: float = 0.0

    async def alter(self, num: float) -> None:
        old = self.value
        self.value += num
        await self.state.trigger('rp_changed', old=old, new=self.value)

    def alter_max(self, num: float) -> None:
        self.max += num

    def clamp(self) -> None:
        self.value = Utils.clamp(self.value, self.min, self.max)


class State:
    game: 'CoreGame'

    def __init__(self) -> None:
        self.date = 1
        self.phase = 'action'
        self.cycle = 1
        self.rp = Progress(self, 0.5)
        self.pp = Progress(self)

    def __bool__(self) -> bool:
        if self.rp.value == 0.0:
            return True
        if self.pp.value == 1.0 and self.rp.value > 0.5:
            return True
        return False

    async def trigger(self, event: str, **kwargs) -> None:
        for player in self.game.players.values():
            for name in player.skills:
                skill = self.get_skill(name)
                if event not in skill.triggers:
                    continue
                input_ = skill.input(player.name)
                if input_ is None:
                    return
                output = await player.get_output(io.Input(options={name: input_}), temporal=True)
                await skill.verdict(player.name, output, **kwargs)

    def get_room(self, room: str) -> 'Room':
        return self.game.rooms[room]

    def get_skill(self, skill: str) -> 'Skill':
        return self.game.skills[skill]

    def get_player(self, player: str) -> 'Player':
        return self.game.players[player]


class Room:
    game: 'CoreGame'
    name: str
    connections: list[str]
    allowed_skills: list[str]
    forbidden_skills: list[str]

    def get_room(self, room: str) -> 'Room':
        return self.game.rooms[room]

    def get_skill(self, skill: str) -> 'Skill':
        return self.game.skills[skill]

    def get_player(self, player: str) -> 'Player':
        return self.game.players[player]


class Skill:
    game: 'CoreGame'
    name: str
    audience: str
    kind: str
    priority: int
    consume: int
    triggers: list[str] = []
    data: dict[str, type] = {}

    async def record(self, source: str, output: io.Output | None = None) -> None:
        if output is None:
            output = self.get_player(source).output
        log_data = LogData(
            self.game.id, source, self.game.state.date, self.game.state.phase, self.game.state.cycle, self.name, output.model_dump_json(), output.reason
        )
        await self.game.database.log_insert(log_data.__dict__)
        match self.kind:
            case 'action':
                text = f'[{self.audience}] {source} {self.name}'
            case 'dialogue':
                dialogue = output.params['dialogue']
                text = f'[{self.audience}] {source} said: {dialogue}'
            case 'player':
                player = output.params['player']
                text = f'[{self.audience}] {source} {self.name} {player}'
            case 'choice':
                choice = output.params['choice']
                text = f'[{self.audience}] {source} choose {choice}'
            case 'player_dialogue_pair':
                player = output.params['player']
                dialogue = output.params['dialogue']
                text = f'[{self.audience}] {source} said to {player}: {dialogue}'
            case 'player_choice_pair':
                player = output.params['player']
                choice = output.params['choice']
                text = f'[{self.audience}] {source} {choice} {player}'
            case _:
                assert 0, f'Unknown kind {self.kind}'
        log(text)
        match self.audience:
            case 'public':
                players = list(self.game.players)
            case 'room':
                players = [player for player in self.game.players if self.get_player(player).room == self.get_player(source).room]
            case 'private':
                players = []
            case _:
                assert 0, f'Unknown kind {self.kind}'
        for player in players:
            self.get_player(player).record.append(text)

    def choices(self, source: str) -> list[str]:
        assert 0, 'Not Implemented'

    def players(self, source: str) -> list[str]:
        assert 0, 'Not Implemented'

    def input(self, source: str) -> io.InputOption | None:
        match self.kind:
            case 'action':
                params = {}
            case 'dialogue':
                params = {'dialogue': io.InputParam(kind='text')}
            case 'player':
                players = self.players(source)
                if not players:
                    return None
                params = {'player': io.InputParam(kind='single', candidates=players)}
            case 'choice':
                choices = self.choices(source)
                if not choices:
                    return None
                params = {'choice': io.InputParam(kind='single', candidates=choices)}
            case 'player_dialogue_pair':
                players = self.players(source)
                if not players:
                    return None
                params = {'player': io.InputParam(kind='single', candidates=players), 'dialogue': io.InputParam(kind='text')}
            case 'player_choice_pair':
                players = self.players(source)
                choices = self.choices(source)
                if not players or not choices:
                    return None
                params = {'player': io.InputParam(kind='single', candidates=players), 'choice': io.InputParam(kind='single', candidates=choices)}
            case _:
                assert 0, f'Unknown kind {self.kind}'
        return io.InputOption(params=params)

    def available(self, source: str) -> bool:
        if self.consume > self.get_player(source).ap.value:
            return False
        return True

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        self.get_player(source).ap.consume(self.consume)
        await self.record(source, output)

    def get_room(self, room: str) -> Room:
        return self.game.rooms[room]

    def get_skill(self, skill: str) -> 'Skill':
        return self.game.skills[skill]

    def get_player(self, player: str) -> 'Player':
        return self.game.players[player]


@dataclass
class AP:
    value: int = AP_START
    max: int = AP_MAX
    add: int = AP_ADD

    def refresh(self) -> None:
        self.value = min(self.value + self.add, self.max)

    def consume(self, num: int) -> None:
        self.value = max(self.value - num, 0)


class Player:
    IDLE = io.Output(skill='', params={}, reason='')

    game: 'CoreGame'
    name: str
    controller: str
    model: str
    life: bool
    species: str
    role: str
    room: str
    skills: list[str]

    def __init__(self) -> None:
        self.ap: AP = AP()
        self.record: list[str] = []
        self.incubation: int = 0
        self.data: dict[str, Any] = {}
        self.output: io.Output = self.IDLE

    def init(self) -> None:
        for skill in self.game.skills.values():
            for name, type_ in skill.data.items():
                self.data[name] = type_()

    def get_info(self) -> str:
        return f"""\
\tIt's day {self.game.state.date}, phase {self.game.state.phase}, cycle {self.game.state.cycle}.
\tYou are {self.name}, a {self.role} ({self.species}).
\tYou have {self.ap.value}/{self.ap.max} AP.
\tYou are with {[player.name for player in self.game.players.values() if player != self and player.room == self.room]} in room {self.room}.\
"""

    def get_log(self) -> str:
        return '\n'.join(self.record)

    def random(self, input_: io.Input) -> io.Output:
        skill = random.choice(list(input_.options))
        params = {name: random.choice(param.candidates) if param.candidates else '' for name, param in input_.options[skill].params.items()}
        return io.Output(skill=skill, params=params, reason='')

    async def get_output(self, input_: io.Input, temporal: bool = False) -> io.Output:
        match self.controller:
            case 'random':
                output = self.random(input_)
            case 'ai':
                try:
                    output = await ai.ai(self.game, self, input_)
                except Exception as e:
                    log(f'Error: {e}')
                    output = self.random(input_)
            case _:
                output = self.random(input_)
        if not temporal:
            self.output = output
        return output

    async def verdict(self) -> None:
        if self.output == self.IDLE:
            return
        skill = self.get_skill(self.output.skill)
        skill_priority = skill.priority
        players = self.game.players
        while any(self.get_skill(player.output.skill).priority < skill_priority for player in players.values() if player.output != player.IDLE):
            await asyncio.sleep(1)
        await skill.verdict(self.name)
        self.output = self.IDLE

    async def action(self) -> None:
        skills = [skill for skill in self.skills if self.get_skill(skill).available(self.name)]
        input_ = io.Input(options={skill: option for skill in skills if (option := self.get_skill(skill).input(self.name)) is not None})
        await self.get_output(input_)

    async def speech(self) -> None:
        ...

    async def nominate(self) -> None:
        ...

    async def vote(self) -> None:
        ...

    async def release(self, target: str) -> None:
        ...

    def get_room(self, room: str) -> Room:
        return self.game.rooms[room]

    def get_skill(self, skill: str) -> Skill:
        return self.game.skills[skill]

    def get_player(self, player: str) -> 'Player':
        return self.game.players[player]


CoreGame: TypeAlias = Game[Server, Database, State, Room, Skill, Player]


class Dorms(Room):
    name: str = 'dorms'
    connections: list[str] = ['command']
    allowed_skills: list[str] = ['final_command', 'lockdown']
    forbidden_skills: list[str] = ['boost', 'sabotage', 'monitor', 'escape']


class Command(Room):
    name: str = 'command'
    connections: list[str] = ['dorms', 'lab', 'medbay', 'vents']
    allowed_skills: list[str] = ['final_command', 'lockdown']
    forbidden_skills: list[str] = ['broadcast', 'boost', 'escape']


class Lab(Room):
    name: str = 'lab'
    connections: list[str] = ['command', 'engine', 'vents']
    allowed_skills: list[str] = ['final_command', 'lockdown', 'assimilate', 'falsify', 'overload', 'inspect', 'announce']
    forbidden_skills: list[str] = ['broadcast', 'monitor', 'escape']


class Medbay(Room):
    name: str = 'medbay'
    connections: list[str] = ['command', 'vents']
    allowed_skills: list[str] = ['final_command', 'lockdown', 'assimilate', 'falsify', 'overload', 'purge']
    forbidden_skills: list[str] = ['broadcast', 'boost', 'monitor', 'escape']


class Engine(Room):
    name: str = 'engine'
    connections: list[str] = ['lab', 'vents']
    allowed_skills: list[str] = ['final_command', 'lockdown', 'assimilate', 'falsify', 'overload', 'repair']
    forbidden_skills: list[str] = ['broadcast', 'monitor']


class Vents(Room):
    name: str = 'vents'
    connections: list[str] = ['command', 'lab', 'medbay', 'engine']
    allowed_skills: list[str] = []
    forbidden_skills: list[str] = ['rest', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape']


class GeneralSkill(Skill):
    def available(self, source: str) -> bool:
        if self.game.state.phase != 'action':
            return False
        player = self.get_player(source)
        room = self.get_room(player.room)
        if self.name in room.forbidden_skills:
            return False
        return super().available(source)


class SpecialSkill(Skill):
    def available(self, source: str) -> bool:
        if self.game.state.phase != 'action':
            return False
        player = self.get_player(source)
        room = self.get_room(player.room)
        if self.name not in room.allowed_skills:
            return False
        return super().available(source)


class PassiveSkill(Skill):
    def available(self, source: str) -> bool:
        return False


class Rest(GeneralSkill):
    name: str = 'rest'
    audience: str = 'private'
    kind: str = 'action'
    priority: int = 1
    consume: int = 0


class Move(GeneralSkill):
    name: str = 'move'
    audience: str = 'private'
    kind: str = 'choice'
    priority: int = 2
    consume: int = 0
    data: dict[str, type] = {'track': list[str], 'last_track': list[str]}

    def available(self, source) -> bool:
        if source in self.game.quarantiners:
            return False
        return super().available(source)

    def choices(self, source: str) -> list[str]:
        player = self.get_player(source)
        room = self.get_room(player.room)
        rooms = [self.get_room(connection).name for connection in room.connections]
        if self.game.state.rp.value > 0.5 and 'vents' in rooms:
            rooms.remove('vents')
        return rooms

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        player = self.get_player(source)
        last_room = player.room
        player.room = player.output.params['choice']
        if last_room == 'vents' or player.room == 'vents':
            pass
        else:
            player.data['track'].append(f'{last_room} -> {player.room}')
        if self.game.state.cycle == self.game.ROUNDS:
            player.data['last_track'] = player.data['track']
            player.data['track'] = []


class Broadcast(GeneralSkill):
    name: str = 'broadcast'
    audience: str = 'room'
    kind: str = 'dialogue'
    priority: int = 1
    consume: int = 0


class Whisper(GeneralSkill):
    name: str = 'whisper'
    audience: str = 'private'
    kind: str = 'player_dialogue_pair'
    priority: int = 1
    consume: int = 1

    def players(self, source: str) -> list[str]:
        player = self.get_player(source)
        return [pl for pl in self.game.players if self.get_player(pl).room == player.room]


class Boost(GeneralSkill):
    name: str = 'boost'
    audience: str = 'private'
    kind: str = 'action'
    priority: int = 1
    consume: int = 1

    def available(self, source) -> bool:
        if self.get_player(source).room == 'lab' and self.game.state.rp.value <= 0.5:
            return False
        return super().available(source)

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        player = self.get_player(source)
        if player.room == 'engine':
            await self.game.state.rp.alter(0.05)
        elif player.room == 'lab':
            await self.game.state.pp.alter(0.05)


class Sabotage(GeneralSkill):
    name: str = 'sabotage'
    audience: str = 'private'
    kind: str = 'choice'
    priority: int = 1
    consume: int = 1

    def choices(self, source: str) -> list[str]:
        return ['RP', 'PP']

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        player = self.get_player(source)
        choice = player.output.params['choice']
        if choice == 'RP':
            await self.game.state.rp.alter(-0.05)
        elif choice == 'PP':
            await self.game.state.pp.alter(-0.05)


class Monitor(GeneralSkill):
    name: str = 'monitor'
    audience: str = 'private'
    kind: str = 'player'
    priority: int = 1
    consume: int = 1
    data: dict[str, type] = {'mask_track': bool}

    def players(self, source: str) -> list[str]:
        return [player for player in self.game.players]

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        player = self.get_player(source)
        target = self.game.players[player.output.params['player']]
        if target.data['mask_track']:
            track = random.choice([pl.data['last_track'] for pl in self.game.players.values()])
            target.data['mask_track'] = False
        else:
            track = target.data['last_track']
        track_text = ', '.join(track)
        player.record.append(f"[system] {target.name}'s track: {track_text}")


class Escape(GeneralSkill):
    name: str = 'escape'
    audience: str = 'public'
    kind: str = 'action'
    priority: int = 3
    consume: int = 3

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        player = self.get_player(source)
        await self.game.state.rp.alter(-0.3)
        self.game.state.rp.alter_max(-0.3)
        player.life = False


class FinalCommand(SpecialSkill):
    name: str = 'final_command'
    audience: str = 'public'
    kind: str = 'player'
    priority: int = 1
    consume: int = 0

    def players(self, source: str) -> list[str]:
        return [player for player in self.game.players if self.get_player(player).life]

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        player = self.get_player(source)
        target = self.game.players[player.output.params['player']]
        target.life = False
        for pl in self.game.players.values():
            pl.record.append(f'[system] Captain {player.name} permanently isolates {target.name}')


class Repair(SpecialSkill):
    name: str = 'repair'
    audience: str = 'private'
    kind: str = 'action'
    priority: int = 1
    consume: int = 2

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        await self.game.state.rp.alter(0.2)


class Program(SpecialSkill):
    name: str = 'program'
    audience: str = 'private'
    kind: str = 'action'
    priority: int = 1
    consume: int = 2

    def available(self, source) -> bool:
        if self.game.state.rp.value <= 0.5:
            return False
        return super().available(source)

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        await self.game.state.pp.alter(0.15)


class Inspect(SpecialSkill):
    name: str = 'inspect'
    audience: str = 'private'
    kind: str = 'player'
    priority: int = 1
    consume: int = 2
    data: dict[str, type] = {'mask_inspect': bool}

    def players(self, source: str) -> list[str]:
        return [player for player in self.game.players]

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        player = self.get_player(source)
        target = self.game.players[player.output.params['player']]
        species = target.species
        incubation = target.incubation
        if species in ['human', 'ai']:
            if incubation > 0:
                infected = True
            else:
                infected = False
        else:
            infected = True
        if target.data['mask_inspect']:
            infected = not infected
            target.data['mask_inspect'] = False
        player.record.append(f"[system] {target.name} is {'not' if not infected else ''} infected")


class Purge(SpecialSkill):
    name: str = 'purge'
    audience: str = 'private'
    kind: str = 'player'
    priority: int = 1
    consume: int = 2

    def players(self, source: str) -> list[str]:
        player = self.get_player(source)
        return [pl for pl in self.game.players if self.get_player(pl).room == player.room]

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        player = self.get_player(source)
        target = self.game.players[player.output.params['player']]
        if target.incubation <= 0:
            pass
        elif target.incubation <= 3:
            target.incubation = 0
        else:
            pass


class Announce(SpecialSkill):
    name: str = 'announce'
    audience: str = 'public'
    kind: str = 'dialogue'
    priority: int = 1
    consume: int = 1

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        player = self.get_player(source)
        for pl in self.game.players.values():
            pl.record.append(f"[system] Operator's message: {player.output.params['dialogue']}")


class Assimilate(SpecialSkill):
    name: str = 'assimilate'
    audience: str = 'private'
    kind: str = 'action'
    priority: int = 3
    consume: int = 3

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        player = self.get_player(source)
        for pl in self.game.players.values():
            if pl.room == player.room and pl.species == 'human' and not pl.incubation:
                pl.incubation += 1


class Falsify(SpecialSkill):
    name: str = 'falsify'
    audience: str = 'private'
    kind: str = 'player_choice_pair'
    priority: int = 1
    consume: int = 2
    data: dict[str, type] = {'mask_track': bool, 'mask_inspect': bool}

    def players(self, source: str) -> list[str]:
        return [player for player in self.game.players]

    def choices(self, source: str) -> list[str]:
        return ['track', 'inspect']

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        player = self.get_player(source)
        target = self.game.players[player.output.params['player']]
        choice = player.output.params['choice']
        target.data['mask_' + choice] = True


class Overload(SpecialSkill):
    name: str = 'overload'
    audience: str = 'private'
    kind: str = 'choice'
    priority: int = 1
    consume: int = 2

    def choices(self, source: str) -> list[str]:
        return ['RP', 'PP']

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        player = self.get_player(source)
        choice = player.output.params['choice']
        if choice == 'RP':
            await self.game.state.rp.alter(-0.2)
        elif choice == 'PP':
            await self.game.state.pp.alter(-0.2)


class Lockdown(SpecialSkill):
    name: str = 'lockdown'
    audience: str = 'public'
    kind: str = 'player_choice_pair'
    priority: int = 1
    consume: int = 2
    data: dict[str, type] = {'lockdown': str}

    def players(self, source: str) -> list[str]:
        return [player for player in self.game.players]

    def choices(self, source: str) -> list[str]:
        return [room for room in self.game.rooms if room != 'dorms']

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        player = self.get_player(source)
        target = self.game.players[player.output.params['player']]
        choice = player.output.params['choice']
        target.data['lockdown'] = choice


class Administrator(SpecialSkill):
    name: str = 'administrator'
    audience: str = 'private'
    kind: str = 'choice'
    priority: int = 1
    consume: int = 0
    triggers: list[str] = ['rp_changed']
    data: dict[str, type] = {'administrator': bool}

    def choices(self, source: str) -> list[str]:
        return ['block', 'allow']

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        assert output is not None
        player = self.get_player(source)
        choice = output.params['choice']
        if choice == 'block':
            self.game.state.rp.value = kwargs['old']
            player.data['administrator'] = False


class LayLow(PassiveSkill):
    name: str = 'lay_low'
    audience: str = 'public'
    kind: str = 'action'
    priority: int = 1
    consume: int = 1
    data: dict[str, type] = {'lay_low': bool}

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        assert output is not None
        player = self.get_player(source)
        player.ap.value = 0
        self.game.quarantiners.remove(source)
        for pl in self.game.players.values():
            pl.record.append(f'[system] {source} is a Survivor.')


class LastConfession(PassiveSkill):
    name: str = 'last_confession'
    audience: str = 'public'
    kind: str = 'player'
    priority: int = 1
    consume: int = 0
    data: dict[str, type] = {'last_confession': bool}

    def players(self, source: str) -> list[str]:
        return [player for player in self.game.players]

    async def verdict(self, source: str, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(source, output, **kwargs)
        assert output is not None
        player = self.get_player(source)
        target = self.game.players[player.output.params['player']]
        for pl in self.game.players.values():
            pl.record.append(f'[system] {source} is a Redeemer.')
            pl.record.append(f'[system] {target.name} is a {NotImplemented}.')


class Captain(Player):
    role: str = 'captain'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'final_command']


class Engineer(Player):
    role: str = 'engineer'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'repair']


class Scientist(Player):
    role: str = 'scientist'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'program']


class Supervisor(Player):
    role: str = 'supervisor'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'inspect']


class Medic(Player):
    role: str = 'medic'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'purge']


class Operator(Player):
    role: str = 'operator'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'announce']


class Source(Player):
    role: str = 'source'
    species: str = 'symbiont'
    room: str = 'dorms'
    skills: list[str] = ['rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'assimilate']


class Deceiver(Player):
    role: str = 'deceiver'
    species: str = 'symbiont'
    room: str = 'dorms'
    skills: list[str] = ['rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'falsify']


class Saboteur(Player):
    role: str = 'saboteur'
    species: str = 'symbiont'
    room: str = 'dorms'
    skills: list[str] = ['rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'overload']


class AI(Player):
    role: str = 'ai'
    species: str = 'ai'
    room: str = 'dorms'
    skills: list[str] = ['rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'lockdown', 'administrator']


class Survivor(Player):
    role: str = 'survivor'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'lay_low']


class Redeemer(Player):
    role: str = 'redeemer'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'last_confession']


def load_mod(game: CoreGame, users: list[str]) -> None:
    random.shuffle(users)

    state = State()
    state.game = game

    rooms: dict[str, Room] = {'dorms': Dorms(), 'command': Command(), 'lab': Lab(), 'medbay': Medbay(), 'engine': Engine(), 'vents': Vents()}
    for room in rooms.values():
        room.game = game

    skills: dict[str, Skill] = {
        'rest': Rest(),
        'move': Move(),
        'broadcast': Broadcast(),
        'whisper': Whisper(),
        'boost': Boost(),
        'sabotage': Sabotage(),
        'monitor': Monitor(),
        'escape': Escape(),
        'final_command': FinalCommand(),
        'repair': Repair(),
        'program': Program(),
        'inspect': Inspect(),
        'purge': Purge(),
        'announce': Announce(),
        'assimilate': Assimilate(),
        'falsify': Falsify(),
        'overload': Overload(),
        'lockdown': Lockdown(),
        'administrator': Administrator(),
        'lay_low': LayLow(),
        'last_confession': LastConfession(),
    }
    for skill in skills.values():
        skill.game = game

    roles: dict[str, Player] = {
        'captain': Captain(),
        'engineer': Engineer(),
        'scientist': Scientist(),
        'supervisor': Supervisor(),
        'medic': Medic(),
        'operator': Operator(),
        'source': Source(),
        'deceiver': Deceiver(),
        'saboteur': Saboteur(),
        'ai': AI(),
        'survivor': Survivor(),
        'redeemer': Redeemer(),
    }
    for name, role in zip(users, roles.values()):
        role.game = game
        role.name = name
        role.life = True
        role.controller = 'random'
    players: dict[str, Player] = {player.name: player for player in roles.values()}

    game.state = state
    game.rooms = rooms
    game.skills = skills
    game.players = players
    game.quarantiners = []

    for player in game.players.values():
        player.init()
