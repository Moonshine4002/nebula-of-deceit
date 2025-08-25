from dataclasses import dataclass


@dataclass
class LogData:
    game: int
    user: str
    date: int
    phase: str
    cycle: int
    audience: str
    type: str
    skill: str
    dialogue: str = ''
    seat: int = 0
    word: str = ''
    comment: str = ''
