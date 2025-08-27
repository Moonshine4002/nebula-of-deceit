import re
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator


class InputAction(BaseModel):
    type: Literal['action']
    skill: str


class InputDialogue(BaseModel):
    type: Literal['dialogue']
    skill: str


class InputSeat(BaseModel):
    type: Literal['seat']
    skill: str
    seats: list[int]


class InputWord(BaseModel):
    type: Literal['word']
    skill: str
    words: list[str]


class InputSeatDialogue(BaseModel):
    type: Literal['seat_dialogue_pair']
    skill: str
    seats: list[int]


class InputSeatWord(BaseModel):
    type: Literal['seat_word_pair']
    skill: str
    seats: list[int]
    words: list[str]


InputSkill = Annotated[InputAction | InputDialogue | InputSeat | InputWord | InputSeatDialogue | InputSeatWord, Field(discriminator='type')]


class Input(BaseModel):
    inputs: list[InputSkill]
    prompt: dict[str, str]


class OutputAction(BaseModel):
    type: Literal['action']
    skill: str
    reason: str


class OutputDialogue(BaseModel):
    type: Literal['dialogue']
    skill: str
    dialogue: str
    reason: str


class OutputSeat(BaseModel):
    type: Literal['seat']
    skill: str
    seat: int
    reason: str


class OutputWord(BaseModel):
    type: Literal['word']
    skill: str
    word: str
    reason: str


class OutputSeatDialogue(BaseModel):
    type: Literal['seat_dialogue_pair']
    skill: str
    seat: int
    dialogue: str
    reason: str


class OutputSeatWord(BaseModel):
    type: Literal['seat_word_pair']
    skill: str
    seat: int
    word: str
    reason: str


OutputSkill = Annotated[OutputAction | OutputDialogue | OutputSeat | OutputWord | OutputSeatDialogue | OutputSeatWord, Field(discriminator='type')]


class Output(BaseModel):
    output: OutputSkill


class IOValidator(BaseModel):
    input: Input
    output: Output

    @model_validator(mode='after')
    def validator(self) -> Self:
        input_dict = {input_.skill: input_.type for input_ in self.input.inputs}
        output = self.output.output
        if output.skill not in input_dict:
            raise ValueError(f"Invalid skill name '{output.skill}', allowed: {list(input_dict)}")
        elif (output.skill, output.type) not in input_dict.items():
            raise ValueError(f"Invalid skill type '{output.type} for skill name '{output.skill}', " f'should be: {input_dict[output.skill]}')
        input_ = next(i for i in self.input.inputs if i.skill == output.skill)

        if isinstance(input_, InputAction) and isinstance(output, OutputAction):
            pass
        elif isinstance(input_, InputDialogue) and isinstance(output, OutputDialogue):
            pass
        elif isinstance(input_, InputSeat) and isinstance(output, OutputSeat):
            if output.seat not in input_.seats:
                raise ValueError(f"Invalid seat '{output.seat}' for skill name '{output.skill}', " f'allowed: {input_.seats}')
        elif isinstance(input_, InputWord) and isinstance(output, OutputWord):
            if output.word not in input_.words:
                raise ValueError(f"Invalid word '{output.word}' for skill name '{output.skill}', " f'allowed: {input_.words}')
        elif isinstance(input_, InputSeatDialogue) and isinstance(output, OutputSeatDialogue):
            if output.seat not in input_.seats:
                raise ValueError(f"Invalid seat '{output.seat}' for skill name '{output.skill}', " f'allowed: {input_.seats}')
        elif isinstance(input_, InputSeatWord) and isinstance(output, OutputSeatWord):
            if output.seat not in input_.seats:
                raise ValueError(f"Invalid seat '{output.seat}' for skill name '{output.skill}', " f'allowed: {input_.seats}')
            if output.word not in input_.words:
                raise ValueError(f"Invalid word '{output.word}' for skill name '{output.skill}', " f'allowed: {input_.words}')
        else:
            assert 0, 'Unknown IO type'

        return self


def parse(input: Input, content: str) -> Output:
    matches: list[str] = re.findall(r'\{.*\}', content, re.DOTALL)
    if len(matches) != 1:
        raise ValueError(f'Got {len(matches)} matches')
    output = Output.model_validate_json(f'{{"output" : {matches[0]}}}')
    IOValidator(input=input, output=output)
    return output
