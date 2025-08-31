import re
from typing import Any, Self

from pydantic import BaseModel, model_validator


class InputParam(BaseModel):
    kind: str
    candidates: list[Any] = []


class InputOption(BaseModel):
    params: dict[str, InputParam] = {}


class Input(BaseModel):
    options: dict[str, InputOption]


class Output(BaseModel):
    skill: str
    params: dict[str, Any]
    reason: str


class IOValidator(BaseModel):
    input: Input
    output: Output

    @model_validator(mode='after')
    def check_valid(self) -> Self:
        output = self.output
        option = next((option for skill, option in self.input.options.items() if skill == output.skill), None)
        if not option:
            raise ValueError(f'Invalid skill {output.skill}, allowed: {list(self.input.options)}')
        for name, param in option.params.items():
            if param.kind == 'none':
                if name not in output.params:
                    raise ValueError(f'Missing required param {name}')
            elif param.kind == 'single':
                if name not in output.params:
                    raise ValueError(f'Missing required param {name}')
                choice = output.params[name]
                if choice not in param.candidates:
                    raise ValueError(f'Invalid choice {choice} for param {name}, allowed: {param.candidates}')
            elif param.kind == 'multiple':
                if name not in output.params:
                    raise ValueError(f'Missing required param {name}')
                choices = output.params[name]
                if not isinstance(choices, list):
                    raise ValueError(f'Param {name} must be a list')
                if set(choices) - set(param.candidates):
                    raise ValueError(f'Invalid choices {choices} for param {name}, allowed: {param.candidates}')
            elif param.kind == 'number':
                if name not in output.params:
                    raise ValueError(f'Missing required param {name}')
                choice = output.params[name]
                if not isinstance(choice, (int, float)):
                    raise ValueError(f'Param {name} must be a number')
            elif param.kind == 'text':
                if name not in output.params:
                    raise ValueError(f'Missing required param {name}')
            else:
                raise ValueError(f'Unknown param kind {param.kind}')
        return self


def parse(input: Input, content: str) -> Output:
    matches: list[str] = re.findall(r'\{.*\}', content, re.DOTALL)
    if len(matches) != 1:
        raise ValueError(f'Got {len(matches)} matches (more than one)')
    output = Output.model_validate_json(matches[0])
    IOValidator(input=input, output=output)
    return output


def prompt(input: Input) -> str:
    outputs: list[dict[str, str | dict[str, str]]] = []
    for skill, option in input.options.items():
        params: dict[str, str] = {}
        for name, param in option.params.items():
            if param.kind == 'none':
                params[name] = 'null'
            elif param.kind == 'single':
                params[name] = f"<single: choose 1 from [{' | '.join(map(str, param.candidates))}]>"
            elif param.kind == 'multiple':
                params[name] = f"<multiple: choose 0 or more from [{' | '.join(map(str, param.candidates))}]>"
            elif param.kind == 'number':
                params[name] = '<number: integer or float>'
            elif param.kind == 'text':
                params[name] = '<text>'
            else:
                raise ValueError(f'Unknown param kind {param.kind}')
        output: dict[str, str | dict[str, str]] = {'reason': '<reason>', 'skill': skill, 'params': params}
        outputs.append(output)
    skills_text = '\n'.join(f'\t{output}'.replace("'", '"') for output in outputs)
    return f"""\
Note:
- Choose ONLY ONE json format below and fill it with actual values.
{skills_text}
- reason = Your private reasoning (not visible to players): \
analyze situation, infer identities, explain strategy, predict risks.
- skill: do not change this field.\
"""
