from copy import copy
from dataclasses import dataclass, field
import random

from ...game import protocol

mod_name = 'Vanilla'


class utils:
    @staticmethod
    def clamp(value, min_value: float, max_value: float):
        return max(min(value, max_value), min_value)


@dataclass
class Progress:
    value: float = 0.0
    max: float = 1.0
    min: float = 0.0

    def alter(self, num: float) -> None:
        self.value = utils.clamp(self.value + num, self.min, self.max)


@dataclass
class GameState:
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
    name: str
    connections: list[protocol.Room] = field(default_factory=list)
    allowed_skills: list[str] = field(default_factory=list)
    forbidden_skills: list[str] = field(default_factory=list)
    passive_skills: list[str] = field(default_factory=list)


dorms = Room('dorms')
command = Room('command')
lab = Room('Lab')
medbay = Room('medbay')
engine = Room('engine')
vents = Room('vents')
dorms.connections = [command]
command.connections = [dorms, lab, medbay]
lab.connections = [command, engine]
medbay.connections = [command]
engine.connections = [lab]
vents.connections = [command, lab, medbay, engine]
rooms: list[protocol.Room] = [dorms, command, lab, medbay, engine, vents]


@dataclass
class AP:
    value: int = 2
    max: int = 3
    add: int = 2

    def refresh(self) -> None:
        self.value = min(self.value + self.add, self.max)

    def consume(self, num: int) -> None:
        self.value = max(self.value - num, 0)


@dataclass
class Player:
    name: str
    room: protocol.Room
    general_skills: list[str] = field(default_factory=list)
    special_skills: list[str] = field(default_factory=list)
    passive_skills: list[str] = field(default_factory=list)

    ap: AP = field(default_factory=AP)
    skill: str = ''

    async def action(self) -> None:
        def foo(pl, skills):
            skill = random.choice(skills)
            return skill

        general_skills = set(self.general_skills) - set(self.room.forbidden_skills)
        special_skills = set(self.special_skills) & set(self.room.allowed_skills)
        skills = list(general_skills | special_skills)
        self.skill = foo(self, skills)

    async def verdict(self) -> None:
        match self.skill:
            case _:
                print(f'{self.name} uses {self.skill}')

    async def speech(self) -> None:
        ...

    async def nominate(self) -> None:
        ...

    async def vote(self) -> None:
        ...

    async def release(self, player: protocol.Player) -> None:
        ...


general_skills = ['rest', 'move', 'broadcast', 'whisper', 'boost', 'sabotage', 'escape']
captain = Player('captain', dorms, copy(general_skills), ['last_command'], [])
engineer = Player('engineer', dorms, copy(general_skills), ['repair'], [])
scientist = Player('scientist', dorms, copy(general_skills), ['program'], [])
supervisor = Player('supervisor', dorms, copy(general_skills), ['inspect'], [])
medic = Player('medic', dorms, copy(general_skills), ['purge'], [])
operator = Player('operator', dorms, copy(general_skills), ['announce'], [])
source = Player('source', dorms, copy(general_skills), ['assimilate'], [])
deceiver = Player('deceiver', dorms, copy(general_skills), ['falsify'], [])
saboteur = Player('saboteur', dorms, copy(general_skills), ['overload'], [])
ai = Player(
    'ai', dorms, copy(general_skills), ['lockdown'], ['awareness', 'firewall', 'immune']
)
survivor = Player('survivor', dorms, copy(general_skills), ['last_stand'], [])
redeemer = Player('redeemer', dorms, copy(general_skills), ['dying_truth'], [])
captain.general_skills.remove('escape')

players: list[protocol.Player] = [
    captain,
    engineer,
    scientist,
    supervisor,
    medic,
    operator,
    source,
    deceiver,
    saboteur,
    ai,
    survivor,
    redeemer,
]

game_state = GameState()


def load_mod(game: protocol.Game) -> None:
    game.state = game_state
    game.rooms = rooms
    game.players = players
    game.quarantiners = []
