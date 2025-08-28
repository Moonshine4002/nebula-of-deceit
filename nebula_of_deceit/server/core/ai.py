from openai import OpenAI, AsyncOpenAI
from openai.types.chat.chat_completion_message_param import ChatCompletionMessageParam

from ...common import io
from ...common.log import log
from ...common.config import config
from .protocol import Game, Player, TServer, TDatabase, TState, TRoom, TSkill


language = config['ai']['language']
api_key = config['ai']['api_key']
base_url = config['ai']['base_url']

client = OpenAI(api_key=api_key, base_url=base_url)
async_client = AsyncOpenAI(api_key=api_key, base_url=base_url)


async def ai(game: Game, player: Player, input_: io.Input) -> io.Output:
    prompt = get_prompt(game, player, input_)
    messages: list[ChatCompletionMessageParam] = []
    messages.append({'role': 'user', 'content': prompt})
    log(prompt)
    errors = 0
    while True:
        chat_completion = await async_client.chat.completions.create(messages=messages, model=player.model)
        content = chat_completion.choices[0].message.content
        try:
            if not content:
                raise ValueError('empty output')
            output = io.parse(input_, content)
        except Exception as e:
            errors += 1
            if errors == 3:
                raise
            log(f'Error: {e}')
            messages.append({'role': 'assistant', 'content': content})
            messages.append({'role': 'system', 'content': f'You output in wrong format, error: {e}'})
        else:
            log(content)
            break
    return output


prompt_frame = """\
{rule}

---

# Prompt
You are playing a game called Nebula of Deceit, \
with the rulebook above and other information below. \
Now you should choose one skill from the skill list, \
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

## Output format:
{prompt}
- Output using "{language}".
"""


def player_text(player: Player) -> str:
    return f'\tYou are {player.name}, a {player.role} ({player.species}).'


def players_text(game: Game[TServer, TDatabase, TState, TRoom, TSkill, Player]) -> str:
    return '\n'.join(f'\tname: {player.name}, role: {player.role}, species: {player.species}' for player in game.players.values())


def get_prompt(game: Game, player: Player, input_: io.Input) -> str:
    prompt = prompt_frame.format(
        rule=game.RULE, player=player_text(player), players=players_text(game), log=player.get_log(), prompt=io.prompt(input_), language=language
    )
    return prompt
