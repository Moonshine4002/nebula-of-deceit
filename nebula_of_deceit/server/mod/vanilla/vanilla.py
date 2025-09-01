import asyncio
from collections import Counter
from collections.abc import Callable
from copy import copy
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
INCUBATE = 3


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
        self.malfunction = ''

    def __bool__(self) -> bool:
        self.rp.clamp()
        self.pp.clamp()

        end = False

        if self.rp.value == 0.0:
            end = True
        elif self.date == ROUNDS * 2 and self.phase == 'action' and self.cycle == ROUNDS:
            end = True
        elif self.pp.value == 1.0:
            end = True
        elif all(player.species != 'symbiont' for player in self.available_players()):
            end = True
        elif all(player.species != 'human' for player in self.available_players()):
            end = True

        if not end:
            return end

        for player in self.game.players.values():
            if player.ending:
                continue
            if self.rp.value == 0.0:
                player.ending = 'Destruction'
                player.score = -1
            elif player.role == 'redeemer':
                if player.species == 'human':
                    player.ending = 'Watcher'
                    player.score = 3
            elif player.species == 'human':
                if self.date == ROUNDS * 2 and self.phase == 'action' and self.cycle == ROUNDS:
                    if self.rp.value > 0.5:
                        player.ending = 'Go home'
                        player.score = 2
                elif self.pp.value == 1.0:
                    player.ending = 'Scientific'
                    player.score = 3
                elif all(player.species != 'symbiont' for player in self.available_players()):
                    player.ending = 'Military'
                    player.score = 3
            elif player.species == 'symbiont':
                if self.date == ROUNDS * 2 and self.phase == 'action' and self.cycle == ROUNDS:
                    if self.rp.value <= 0.5:
                        player.ending = 'New home'
                        player.score = 2
                elif all(player.species != 'human' for player in self.available_players()):
                    if player.role not in ['source', 'deceiver', 'saboteur']:
                        player.ending = 'Conversion'
                        player.score = 1
                        continue
                    player.ending = 'Conquest'
                    player.score = 3
            elif player.species == 'ai':
                if self.rp.value > 0.5:
                    if self.pp.value < 1.0:
                        player.ending = 'Delivery'
                        player.score = 1
                    else:
                        player.ending = 'Preservation'
                        player.score = 3
            if not player.ending:
                player.ending = 'Failure'
                player.score = -3

        return end

    def wake(self) -> None:
        if 0.0 < self.rp.value <= 0.2:
            self.system_broadcast('Warning: Life support is critically unstable. Oxygen flow is inconsistent.')
        elif 0.2 < self.rp.value <= 0.4:
            self.system_broadcast("The ship's lighting system has failed in several sections. Navigation is unreliable.")
        elif 0.4 < self.rp.value <= 0.6:
            self.system_broadcast('Minor malfunctions reported across engineering. The crew feels growing unease.')
        elif 0.6 < self.rp.value <= 0.8:
            self.system_broadcast('Core systems are strained, but still operational. Routine errors appear in diagnostics.')
        elif 0.8 < self.rp.value <= 1.0:
            self.system_broadcast('The ship is stable, most systems running normally. A fragile calm fills the corridors.')
        if 0.0 == self.pp.value:
            self.system_broadcast('No research has been completed yet. The mystery remains unsolved.')
        elif 0.0 < self.pp.value <= 0.2:
            self.system_broadcast('Initial hypotheses have been proposed. Data is scarce and inconclusive.')
        elif 0.2 < self.pp.value <= 0.4:
            self.system_broadcast('The team identifies repeating patterns in the samples. Early theories emerge.')
        elif 0.4 < self.pp.value <= 0.6:
            self.system_broadcast('Breakthrough achieved: experiments produce consistent results. Hope rises among the crew.')
        elif 0.6 < self.pp.value <= 0.8:
            self.system_broadcast('The research nears completion. Evidence strongly suggests a decisive discovery is close.')
        elif 0.8 < self.pp.value <= 1.0:
            self.system_broadcast('Final analysis underway. The answer is almost within reach.')
        if self.rp.value <= 0.5:
            rooms = list(self.game.rooms)
            rooms.remove('dorms')
            self.malfunction = random.choice(rooms)
            self.system_broadcast(f'The room {self.malfunction} is experiencing a malfunction.')
        for player in self.available_players():
            if player.role != 'ai':
                continue
            self.system_unicast(f'RP: {self.rp.value}, PP: {self.pp.value}.', player)

    def sleep(self) -> None:
        for player in self.available_players():
            player.ap.refresh()
            if player.incubation:
                player.incubation += 1
                self.system_unicast(f'You are infected, incubation day {player.incubation}.', player)
            if player.incubation > INCUBATE:
                if player.role == 'captain':
                    player.life = False
                    return
                player.species = 'symbiont'
                player.incubation = 0
                player.skills = ['speech', 'vote', 'rest', 'move', 'broadcast', 'whisper', 'sabotage']
                self.system_unicast(f'You are converted and lose many skills.', player)
            if player.quarantine:
                player.room = 'dorms'
                player.quarantine -= 1
                self.system_unicast(f'You are in quarantine, {player.quarantine} day left.', player)

            player.data['lockdown'] = player.data['next_lockdown']
            player.data['next_lockdown'] = ''
            player.data['last_track'] = player.data['track']
            player.data['track'] = []
            player.data['mask_track'] = False
            player.data['mask_inspect'] = False
            player.data['administrator'] = True
            player.data['vote'] = ''

    async def trigger(self, event: str, **kwargs) -> None:
        for player in self.available_players():
            for skill in self.available_skills(player):
                if event not in skill.triggers:
                    continue
                if not skill.available(player):
                    continue
                input_ = skill.input(player)
                if input_ is None:
                    continue
                await skill.before_trigger(player, **kwargs)
                output = await player.get_output(io.Input(options={skill.name: input_}), temporal=True)
                await skill.verdict(player, output, **kwargs)

    def get_room(self, room: str) -> 'Room':
        return self.game.rooms[room]

    def get_skill(self, skill: str) -> 'Skill':
        return self.game.skills[skill]

    def get_player(self, source: str) -> 'Player':
        return self.game.players[source]

    def available_rooms(self, player: 'Player') -> list['Room']:
        return [room for room in self.game.rooms.values() if room.available(player)]

    def available_skills(self, player: 'Player') -> list['Skill']:
        return [skill for skill in self.game.skills.values() if skill.available(player)]

    def available_players(self) -> list['Player']:
        return [player for player in self.game.players.values() if player.available()]

    def adjacent_players(self, player: 'Player') -> list['Player']:
        return [rival for rival in self.available_players() if rival.room == player.room and rival != player]

    def system_broadcast(self, message: str):
        for player in self.available_players():
            player.record.append(f'[system] {message}')

    def system_unicast(self, message: str, player: 'Player'):
        player.record.append(f'[system] {message}')


class Room:
    game: 'CoreGame'
    name: str
    connections: list[str]
    allowed_skills: list[str]
    forbidden_skills: list[str]

    def available(self, player: 'Player') -> bool:
        if self.name not in self.game.state.get_room(player.room).connections:
            return False
        if self.game.state.rp.value > 0.5 and self.name == 'vents':
            return False
        if self.game.state.malfunction == self.name:
            return False
        if (lockdown := player.data['lockdown']) and lockdown == self.name:
            return False
        return True


class Skill:
    game: 'CoreGame'
    name: str
    audience: str
    kind: str
    priority: int
    consume: int
    triggers: list[str] = []
    data: dict[str, Any] = {}

    async def record(self, player: 'Player', output: io.Output | None = None) -> None:
        if output is None:
            output = player.output
        source = player.name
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
                target = output.params['player']
                text = f'[{self.audience}] {source} {self.name} {target}'
            case 'choice':
                choice = output.params['choice']
                text = f'[{self.audience}] {source} {self.name} {choice}'
            case 'player_dialogue_pair':
                target = output.params['player']
                dialogue = output.params['dialogue']
                text = f'[{self.audience}] {source} said to {target}: {dialogue}'
            case 'player_choice_pair':
                target = output.params['player']
                choice = output.params['choice']
                text = f'[{self.audience}] {source} {choice} {target}'
            case _:
                assert 0, f'Unknown kind {self.kind}'
        log(text)
        match self.audience:
            case 'public':
                rivals = self.game.state.available_players()
            case 'room':
                rivals = self.game.state.adjacent_players(player) + [player]
            case 'private':
                rivals = [player]
            case _:
                assert 0, f'Unknown kind {self.kind}'
        for rival in rivals:
            rival.record.append(text)

    def players(self, player: 'Player') -> list[str]:
        assert 0, 'Not Implemented'

    def choices(self, player: 'Player') -> list[str]:
        assert 0, 'Not Implemented'

    def input(self, player: 'Player') -> io.InputOption | None:
        match self.kind:
            case 'action':
                params = {}
            case 'dialogue':
                params = {'dialogue': io.InputParam(kind='text')}
            case 'player':
                targets = self.players(player)
                if not targets:
                    return None
                params = {'player': io.InputParam(kind='single', candidates=targets)}
            case 'choice':
                choices = self.choices(player)
                if not choices:
                    return None
                params = {'choice': io.InputParam(kind='single', candidates=choices)}
            case 'player_dialogue_pair':
                targets = self.players(player)
                if not targets:
                    return None
                params = {'player': io.InputParam(kind='single', candidates=targets), 'dialogue': io.InputParam(kind='text')}
            case 'player_choice_pair':
                targets = self.players(player)
                choices = self.choices(player)
                if not targets or not choices:
                    return None
                params = {'player': io.InputParam(kind='single', candidates=targets), 'choice': io.InputParam(kind='single', candidates=choices)}
            case _:
                assert 0, f'Unknown kind {self.kind}'
        return io.InputOption(params=params)

    def available(self, player: 'Player') -> bool:
        if self.name not in player.skills:
            return False
        if self.consume > player.ap.value:
            return False
        return True

    async def before_trigger(self, player: 'Player', **kwargs) -> None:
        pass

    async def verdict(self, player: 'Player', output: io.Output | None = None, **kwargs) -> None:
        player.ap.consume(self.consume)
        await self.record(player, output)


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
        self.quarantine: int = 0
        self.incubation: int = 0
        self.ap: AP = AP()
        self.record: list[str] = []
        self.data: dict[str, Any] = {}
        self.output: io.Output = self.IDLE
        self.ending: str = ''
        self.score: int = 0

    def init(self) -> None:
        for skill in self.game.skills.values():
            for name, data in skill.data.items():
                self.data[name] = copy(data)

    def get_info(self) -> str:
        return f"""\
\tIt's day {self.game.state.date}, phase {self.game.state.phase}, cycle {self.game.state.cycle}.
\tYou are {self.name}, a {self.role} ({self.species}).
\tYou have {self.ap.value}/{self.ap.max} AP.
\tYou are with {[rival.name for rival in self.game.state.adjacent_players(self)]} in room {self.room}.\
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

    def available(self) -> bool:
        if not self.life:
            return False
        return True

    async def verdict(self) -> None:
        output = self.output
        if output == self.IDLE:
            return
        skill = self.game.state.get_skill(output.skill)
        skill_priority = skill.priority
        while any(
            self.game.state.get_skill(rival.output.skill).priority < skill_priority
            for rival in self.game.state.available_players()
            if rival.output != rival.IDLE
        ):
            await asyncio.sleep(1)
        await skill.verdict(self)
        self.output = self.IDLE

    async def action(self) -> None:
        skills = [skill for skill in self.game.state.available_skills(self) if not isinstance(skill, PassiveSkill)]
        input_ = io.Input(options={skill.name: option for skill in skills if (option := skill.input(self)) is not None})
        if not input_.options:
            return
        await self.get_output(input_)

    async def speech(self) -> None:
        await self.action()

    async def vote(self) -> None:
        await self.action()


CoreGame: TypeAlias = Game[Server, Database, State, Room, Skill, Player]


class Dorms(Room):
    name: str = 'dorms'
    connections: list[str] = ['command']
    allowed_skills: list[str] = ['final_command', 'lockdown']
    forbidden_skills: list[str] = ['boost', 'sabotage', 'monitor', 'escape']


class Command(Room):
    name: str = 'command'
    connections: list[str] = ['dorms', 'lab', 'medbay', 'vents']
    allowed_skills: list[str] = ['final_command', 'lockdown', 'assimilate', 'falsify', 'overload', 'inspect', 'announce']
    forbidden_skills: list[str] = ['broadcast', 'boost', 'escape']


class Lab(Room):
    name: str = 'lab'
    connections: list[str] = ['command', 'engine', 'vents']
    allowed_skills: list[str] = ['final_command', 'lockdown', 'assimilate', 'falsify', 'overload', 'program']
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
    def available(self, player: Player) -> bool:
        if self.game.state.phase != 'action':
            return False
        room = self.game.state.get_room(player.room)
        if self.name in room.forbidden_skills:
            return False
        return super().available(player)


class SpecialSkill(Skill):
    def available(self, player: Player) -> bool:
        if self.game.state.phase != 'action':
            return False
        room = self.game.state.get_room(player.room)
        if self.name not in room.allowed_skills:
            return False
        return super().available(player)


class PassiveSkill(Skill):
    def available(self, player: Player) -> bool:
        return super().available(player)


class Rest(GeneralSkill):
    name: str = 'rest'
    audience: str = 'private'
    kind: str = 'action'
    priority: int = 1
    consume: int = 0

    def available(self, player: Player) -> bool:
        if self.game.state.phase == 'action':
            if player.room == 'vents':
                return False
            return True
        elif self.game.state.phase == 'speech':
            return True
        elif self.game.state.phase == 'vote':
            return False
        return True


class Move(GeneralSkill):
    name: str = 'move'
    audience: str = 'private'
    kind: str = 'choice'
    priority: int = 2
    consume: int = 0
    data: dict[str, Any] = {'track': [], 'last_track': []}

    def available(self, player: Player) -> bool:
        if player.quarantine:
            return False
        return super().available(player)

    def choices(self, player: Player) -> list[str]:
        return [room.name for room in self.game.state.available_rooms(player)]

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        last_room = player.room
        player.room = player.output.params['choice']
        if last_room != 'vents' and player.room != 'vents':
            player.data['track'].append(f'{last_room} -> {player.room}')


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

    def players(self, player: Player) -> list[str]:
        return [player.name for player in self.game.state.adjacent_players(player)]


class Boost(GeneralSkill):
    name: str = 'boost'
    audience: str = 'private'
    kind: str = 'action'
    priority: int = 1
    consume: int = 1

    def available(self, player: Player) -> bool:
        if player.room == 'lab' and self.game.state.rp.value <= 0.5:
            return False
        return super().available(player)

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        if player.room == 'engine':
            await self.game.state.rp.alter(0.05)
            if any(player.role == 'engineer' for player in self.game.state.adjacent_players(player)):
                await self.game.state.rp.alter(0.05)
        elif player.room == 'lab':
            await self.game.state.pp.alter(0.05)
            if any(player.role == 'scientist' for player in self.game.state.adjacent_players(player)):
                await self.game.state.rp.alter(0.05)


class Sabotage(GeneralSkill):
    name: str = 'sabotage'
    audience: str = 'private'
    kind: str = 'choice'
    priority: int = 1
    consume: int = 1

    def choices(self, player: Player) -> list[str]:
        return ['RP', 'PP']

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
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
    data: dict[str, Any] = {'last_track': [], 'mask_track': False}

    def players(self, player: Player) -> list[str]:
        return [rival.name for rival in self.game.state.available_players()]

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        target = player.output.params['player']
        rival = self.game.state.get_player(target)
        if rival.data['mask_track']:
            rival2 = random.choice(self.game.state.available_players())
            track = rival2.data['last_track']
            rival.data['mask_track'] = False
        else:
            track = rival.data['last_track']
        track_text = ', '.join(track)
        self.game.state.system_unicast(f"{rival.name}'s track: {track_text}", player)


class Escape(GeneralSkill):
    name: str = 'escape'
    audience: str = 'public'
    kind: str = 'action'
    priority: int = 4
    consume: int = 3

    def available(self, player: Player) -> bool:
        rivals = self.game.state.adjacent_players(player)
        if rivals:
            return False
        if player.species == 'symbiont':
            return False
        return super().available(player)

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        player.life = False
        player.ending = 'Evacuation'
        player.score = 1
        if player.role == 'survivor':
            player.ending = 'Survival'
            player.score = 3
        await self.game.state.rp.alter(-0.3)
        self.game.state.rp.alter_max(-0.3)
        if all(player.species != 'human' for player in self.game.state.available_players()):
            for player in self.game.players.values():
                if player.ending:
                    continue
                if player.species == 'human':
                    player.ending = 'Evacuation'
                    player.score = 1
                elif player.species == 'symbiont':
                    player.ending = 'Failure'
                    player.score = -3
                elif player.species == 'ai':
                    player.ending = 'Failure'
                    player.score = -3


class FinalCommand(SpecialSkill):
    name: str = 'final_command'
    audience: str = 'private'
    kind: str = 'player'
    priority: int = 1
    consume: int = 0
    data: dict[str, Any] = {'final_command': True}

    def available(self, player: Player) -> bool:
        if not player.data['final_command']:
            return False
        return super().available(player)

    def players(self, player: Player) -> list[str]:
        return [rival.name for rival in self.game.state.available_players()]

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        target = player.output.params['player']
        rival = self.game.state.get_player(target)
        rival.life = False
        player.data['final_command'] = False
        self.game.state.system_broadcast(f'Captain {player.name} permanently isolates {target}')


class Repair(SpecialSkill):
    name: str = 'repair'
    audience: str = 'private'
    kind: str = 'action'
    priority: int = 1
    consume: int = 2

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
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

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        await self.game.state.pp.alter(0.15)


class Inspect(SpecialSkill):
    name: str = 'inspect'
    audience: str = 'private'
    kind: str = 'player'
    priority: int = 1
    consume: int = 2
    data: dict[str, Any] = {'mask_inspect': False}

    def players(self, player: Player) -> list[str]:
        return [rival.name for rival in self.game.state.available_players()]

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        target = player.output.params['player']
        rival = self.game.state.get_player(target)
        species = rival.species
        if species == 'symbiont' or rival.incubation:
            infected = True
        else:
            infected = False
        if rival.data['mask_inspect']:
            infected = not infected
            rival.data['mask_inspect'] = False
        self.game.state.system_unicast(f"{target} is {'not' if not infected else ''} infected", player)


class Purge(SpecialSkill):
    name: str = 'purge'
    audience: str = 'private'
    kind: str = 'player'
    priority: int = 1
    consume: int = 2

    def players(self, player: Player) -> list[str]:
        return [player.name for player in self.game.state.adjacent_players(player)]

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        target = player.output.params['player']
        rival = self.game.state.get_player(target)
        rival.incubation = 0


class Announce(SpecialSkill):
    name: str = 'announce'
    audience: str = 'private'
    kind: str = 'dialogue'
    priority: int = 1
    consume: int = 1

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        self.game.state.system_broadcast(f"Operator's message: {player.output.params['dialogue']}")


class Assimilate(SpecialSkill):
    name: str = 'assimilate'
    audience: str = 'private'
    kind: str = 'action'
    priority: int = 1
    consume: int = 3
    data: dict[str, Any] = {'extra_ap': 0}

    def available(self, player: Player) -> bool:
        if self.name not in player.skills:
            return False
        if self.consume + player.data['extra_ap'] > player.ap.value:
            return False
        return super().available(player)

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        player.ap.consume(self.consume + player.data['extra_ap'])
        await self.record(player, output)
        for rival in self.game.state.adjacent_players(player):
            if rival.species == 'human' and not rival.incubation:
                rival.incubation += 1
        player.data['extra_ap'] += 1
        player.ap.max += 1


class Falsify(SpecialSkill):
    name: str = 'falsify'
    audience: str = 'private'
    kind: str = 'player_choice_pair'
    priority: int = 1
    consume: int = 2
    data: dict[str, Any] = {'mask_track': False, 'mask_inspect': False}

    def players(self, player: Player) -> list[str]:
        return [rival.name for rival in self.game.state.available_players()]

    def choices(self, player: Player) -> list[str]:
        return ['track', 'inspect']

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        target = player.output.params['player']
        rival = self.game.state.get_player(target)
        choice = player.output.params['choice']
        rival.data['mask_' + choice] = True


class Overload(SpecialSkill):
    name: str = 'overload'
    audience: str = 'private'
    kind: str = 'choice'
    priority: int = 1
    consume: int = 2

    def choices(self, player: Player) -> list[str]:
        return ['RP', 'PP']

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        choice = player.output.params['choice']
        if choice == 'RP':
            await self.game.state.rp.alter(-0.2)
        elif choice == 'PP':
            await self.game.state.pp.alter(-0.2)


class Lockdown(SpecialSkill):
    name: str = 'lockdown'
    audience: str = 'private'
    kind: str = 'player_choice_pair'
    priority: int = 1
    consume: int = 1
    data: dict[str, Any] = {'lockdown': '', 'next_lockdown': ''}

    def available(self, player: Player) -> bool:
        if self.game.state.rp.value <= 0.5:
            return False
        return super().available(player)

    def players(self, player: Player) -> list[str]:
        return [rival.name for rival in self.game.state.available_players()]

    def choices(self, player: Player) -> list[str]:
        return [room for room in self.game.rooms if room != 'dorms']

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        target = player.output.params['player']
        rival = self.game.state.get_player(target)
        choice = player.output.params['choice']
        rival.data['next_lockdown'] = choice
        self.game.state.system_broadcast(f'{target} is prohibited from entering the {choice} tomorrow.')


class Administrator(PassiveSkill):
    name: str = 'administrator'
    audience: str = 'private'
    kind: str = 'choice'
    priority: int = 3
    consume: int = 0
    triggers: list[str] = ['rp_changed']
    data: dict[str, Any] = {'administrator': True}

    def available(self, player: Player) -> bool:
        if not player.data['administrator']:
            return False
        if self.game.state.rp.value <= 0.5:
            return False
        return super().available(player)

    def choices(self, player: Player) -> list[str]:
        return ['block', 'allow']

    async def before_trigger(self, player: Player, **kwargs) -> None:
        await super().before_trigger(player, **kwargs)
        self.game.state.system_unicast(f"Old rp: {kwargs['old']}; New rp: {kwargs['new']}.", player)

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        assert output is not None
        choice = output.params['choice']
        if choice == 'block':
            self.game.state.rp.value = kwargs['old']
            player.data['administrator'] = False


class LayLow(PassiveSkill):
    name: str = 'lay_low'
    audience: str = 'public'
    kind: str = 'choice'
    priority: int = 1
    consume: int = 1
    triggers: list[str] = ['quarantine']
    data: dict[str, Any] = {'lay_low': True}

    def available(self, player: Player) -> bool:
        if not player.data['lay_low']:
            return False
        return super().available(player)

    def choices(self, player: Player) -> list[str]:
        return ['use', 'abstain']

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        assert output is not None
        choice = output.params['choice']
        if choice == 'abstain':
            return
        player.ap.value = 0
        self.quarantine = 0
        player.data['lay_low'] = False
        self.game.state.system_broadcast(f'{player.name} is a Survivor.')


class LastConfession(PassiveSkill):
    name: str = 'last_confession'
    audience: str = 'public'
    kind: str = 'player_choice_pair'
    priority: int = 1
    consume: int = 0
    triggers: list[str] = ['quarantine']
    data: dict[str, Any] = {'last_confession': True}

    def available(self, player: Player) -> bool:
        if not player.data['last_confession']:
            return False
        return super().available(player)

    def players(self, player: Player) -> list[str]:
        return [rival.name for rival in self.game.state.available_players()]

    def choices(self, player: Player) -> list[str]:
        return ['use', 'abstain']

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        assert output is not None
        choice = output.params['choice']
        if choice == 'abstain':
            return
        target = output.params['player']
        rival = self.game.state.get_player(target)
        player.data['last_confession'] = False
        self.game.state.system_broadcast(f'{player.name} is a Redeemer.')
        self.game.state.system_broadcast(f'{target} is a {rival.species}.')


class Speech(GeneralSkill):
    name: str = 'speech'
    audience: str = 'public'
    kind: str = 'dialogue'
    priority: int = 1
    consume: int = 0

    def available(self, player: Player) -> bool:
        if self.game.state.phase != 'speech':
            return False
        return True


class Vote(GeneralSkill):
    name: str = 'vote'
    audience: str = 'public'
    kind: str = 'player'
    priority: int = 1
    consume: int = 0
    data: dict[str, Any] = {'vote': ''}

    def available(self, player: Player) -> bool:
        if self.game.state.phase != 'vote':
            return False
        if player.quarantine:
            return False
        return True

    def players(self, player: Player) -> list[str]:
        return [rival.name for rival in self.game.state.available_players() if not rival.quarantine] + ['abstain']

    async def verdict(self, player: Player, output: io.Output | None = None, **kwargs) -> None:
        await super().verdict(player, output, **kwargs)
        target = player.output.params['player']
        player.data['vote'] = target

        rivals = [rival for rival in self.game.state.available_players() if not rival.quarantine]
        if player != next(iter(rivals)):
            return
        while any(not rival.data['vote'] for rival in rivals):
            await asyncio.sleep(1)
        counter = Counter[str](rival.data['vote'] for rival in rivals)
        max_vote = max(counter.values())
        candidates = [candidate for candidate, vote in counter.items() if vote == max_vote]
        if 'abstain' in candidates or len(candidates) > 1:
            self.game.state.system_broadcast('No one is quarantined')
            return
        target = next(iter(candidates))
        rival = self.game.state.get_player(target)
        self.game.state.system_broadcast(f'{rival.name} is quarantined')
        rival.quarantine = max_vote
        await rival.game.state.trigger('quarantine')


class Captain(Player):
    role: str = 'captain'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['speech', 'vote', 'rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'final_command']


class Engineer(Player):
    role: str = 'engineer'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['speech', 'vote', 'rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'repair']


class Scientist(Player):
    role: str = 'scientist'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['speech', 'vote', 'rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'program']


class Supervisor(Player):
    role: str = 'supervisor'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['speech', 'vote', 'rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'inspect']


class Medic(Player):
    role: str = 'medic'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['speech', 'vote', 'rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'purge']


class Operator(Player):
    role: str = 'operator'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['speech', 'vote', 'rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'announce']


class Source(Player):
    role: str = 'source'
    species: str = 'symbiont'
    room: str = 'dorms'
    skills: list[str] = ['speech', 'vote', 'rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'assimilate']


class Deceiver(Player):
    role: str = 'deceiver'
    species: str = 'symbiont'
    room: str = 'dorms'
    skills: list[str] = ['speech', 'vote', 'rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'falsify']


class Saboteur(Player):
    role: str = 'saboteur'
    species: str = 'symbiont'
    room: str = 'dorms'
    skills: list[str] = ['speech', 'vote', 'rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'overload']


class AI(Player):
    role: str = 'ai'
    species: str = 'ai'
    room: str = 'dorms'
    skills: list[str] = ['speech', 'vote', 'rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'lockdown', 'administrator']


class Survivor(Player):
    role: str = 'survivor'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['speech', 'vote', 'rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'lay_low']


class Redeemer(Player):
    role: str = 'redeemer'
    species: str = 'human'
    room: str = 'dorms'
    skills: list[str] = ['speech', 'vote', 'rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'monitor', 'escape', 'last_confession']


def load_mod(game: CoreGame, users: list[str]) -> None:
    random.shuffle(users)

    state = State()
    state.game = game

    rooms: dict[str, Room] = {'dorms': Dorms(), 'command': Command(), 'lab': Lab(), 'medbay': Medbay(), 'engine': Engine(), 'vents': Vents()}
    for room in rooms.values():
        room.game = game

    skills: dict[str, Skill] = {
        'speech': Speech(),
        'vote': Vote(),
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

    for player in game.players.values():
        player.init()
