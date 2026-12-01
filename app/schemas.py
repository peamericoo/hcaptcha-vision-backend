from typing import Literal

from pydantic import BaseModel, Field, model_validator


class Point(BaseModel):
    x: int = Field(ge=0, le=1000, description='Posição horizontal relativa à imagem inteira, de 0 a 1000')
    y: int = Field(ge=0, le=1000, description='Posição vertical relativa à imagem inteira, de 0 a 1000')


class Action(BaseModel):
    kind: Literal['click', 'drag', 'submit']
    point: Point
    destination: Point | None = None

    @model_validator(mode='after')
    def validate_destination(self):
        if self.kind == 'drag' and self.destination is None:
            raise ValueError('Um arraste requer destino')
        if self.kind != 'drag' and self.destination is not None:
            raise ValueError('Destino só é aceito para arraste')
        return self


class BoundingBox(BaseModel):
    left: int = Field(ge=0, le=1000)
    top: int = Field(ge=0, le=1000)
    right: int = Field(ge=0, le=1000)
    bottom: int = Field(ge=0, le=1000)

    @model_validator(mode='after')
    def positive_area(self):
        if self.left >= self.right or self.top >= self.bottom:
            raise ValueError('A área deve ter largura e altura positivas')
        return self


class Prediction(BaseModel):
    found: bool
    challenge_type: Literal['grid', 'point', 'drag', 'other', 'none']
    instruction: str
    bounds: BoundingBox | None
    actions: list[Action] = Field(max_length=30)

    @model_validator(mode='after')
    def validate_actions(self):
        if not self.found:
            if self.bounds is not None or self.actions or self.challenge_type != 'none':
                raise ValueError('Um desafio ausente não deve retornar ações')
            return self
        if self.bounds is None or self.challenge_type == 'none':
            raise ValueError('Um desafio encontrado requer área e tipo')
        for action in self.actions:
            for point in (action.point, action.destination):
                if point and not (self.bounds.left <= point.x <= self.bounds.right and self.bounds.top <= point.y <= self.bounds.bottom):
                    raise ValueError('Ação fora da área do desafio')
        return self


class AnalyzeRequest(BaseModel):
    image_base64: str = Field(max_length=14_000_000)


class CaptureRequest(BaseModel):
    monitor: int = Field(default=1, ge=1)


class SolveRequest(CaptureRequest):
    execute: bool = False
