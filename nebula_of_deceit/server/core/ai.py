from openai import OpenAI, AsyncOpenAI
from openai.types.chat.chat_completion_message_param import ChatCompletionMessageParam

from ...common import io
from ...common import log
from ...common.config import config
from .protocol import Game, TServer, TDatabase, TState, TRoom, TSkill, TPlayer

language = config['ai']['language']
api_key = config['ai']['api_key']
base_url = config['ai']['base_url']

client = OpenAI(api_key=api_key, base_url=base_url)
async_client = AsyncOpenAI(api_key=api_key, base_url=base_url)


async def ai(input_: io.Input) -> io.Output:
    prompt = input_.prompt['prompt']
    messages: list[ChatCompletionMessageParam] = []
    messages.append({'role': 'user', 'content': prompt})
    log.log(prompt)
    errors = 0
    while True:
        chat_completion = await async_client.chat.completions.create(messages=messages, model=input_.prompt['model'])
        content = chat_completion.choices[0].message.content
        try:
            if not content:
                raise ValueError('empty output')
            output = io.parse(input_, content)
        except Exception as e:
            errors += 1
            if errors == 3:
                raise
            log.log(f'Error: {e}')
            messages.append({'role': 'assistant', 'content': content})
            messages.append({'role': 'system', 'content': f'You output in wrong format, error: {e}'})
        else:
            log.log(content)
            break
    return output


prompt_frame = """\
{rule}

---

# Prompt
You are playing a game called Nebula of Deceit. \
Try your best to win the game.

## Tips
- When making a speech, avoid repetitive or meaningless.
- You can reveal your true identity, conceal it, \
or impersonate another role—regardless of your faction.
- Not all information is public, discussing these may expose your identity.

## Your info
{player}

## Game log
{log}

## Available skills
{skills}

## Output format:
- Output using "{language}".
- Choose only one skill from all available skills.
- Please choose one of the following JSON formats and reply strictly according to it:
    {{
        "reason": str,
        "type": Literal["action"],
        "skill": str,
    }}
    {{
        "reason": str,
        "type": Literal["dialogue"],
        "skill": str,
        "dialogue": str,
    }}
    {{
        "reason": str,
        "type": Literal["seat"],
        "skill": str,
        "seat": int,
    }}
    {{
        "reason": str,
        "type": Literal["word"],
        "skill": str,
        "word": str,
    }}
    {{
        "reason": str,
        "type": Literal["seat_dialogue_pair"],
        "skill": str,
        "seat": int,
    }}
    {{
        "reason": str,
        "type": Literal["seat_word_pair"],
        "skill": str,
        "seat": int,
        "word": str,
    }}
    Description of all fields:
        reason: Your reasoning (which will not be public to any player): \
    analyze the current situation, infer player identities and credibility, \
    explain strategy choices, predict potential risks...
        type: choose one from "action", "dialogue", "seat", "word".
        skill: Your chosen skill name in "available skills".
        dialogue: Public or private according to the skill.
        seat: An integer seat number (input 0 as PASS).
        word: A string, your choice.\
"""


def player_text(player: TPlayer) -> str:
    return f'\tYou are {player.name}, a {player.role} ({player.species}) in seat {player.seat}.'


def players_text(game: Game) -> str:
    return '\n'.join(f'\tname: {player.name}, seat: {player.seat}, role: {player.role}, species: {player.species}' for player in game.players.values())


def skill_text(skills: list[io.InputSkill]) -> str:
    skills_list: list[str] = []
    for skill in skills:
        if isinstance(skill, io.InputAction):
            skills_list.append(f'\tSkill type: action; Skill name: {skill.skill}')
        elif isinstance(skill, io.InputDialogue):
            skills_list.append(f'\tSkill type: dialogue; Skill name: {skill.skill}')
        elif isinstance(skill, io.InputSeat):
            skills_list.append(f'\tSkill type: seat; Skill name: {skill.skill}; Seat options: {skill.seats}')
        elif isinstance(skill, io.InputWord):
            skills_list.append(f'\tSkill type: word; Skill name: {skill.skill}; Word options: {skill.words}')
        elif isinstance(skill, io.InputSeatDialogue):
            skills_list.append(f'\tSkill type: seat_dialogue_pair; Skill name: {skill.skill}; Seat options: {skill.seats}')
        elif isinstance(skill, io.InputSeatWord):
            skills_list.append(f'\tSkill type: seat_word_pair; Skill name: {skill.skill}; Seat options: {skill.seats}; Word options: {skill.words}')
        else:
            assert 0, 'Unknown InputSkill'
    return '\n'.join(skills_list)


def get_input(inputs: list[io.InputSkill], rule: str, player: TPlayer, game: Game, log: str) -> io.Input:
    skills = skill_text(inputs)
    prompt = prompt_frame.format(rule=rule, player=player_text(player), players=players_text(game), log=log, skills=skills, language=language)
    return io.Input(inputs=inputs, prompt={'prompt': prompt, 'model': player.model})
