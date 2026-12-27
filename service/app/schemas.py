from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Hypothesis = Literal["H1", "H2"]
Protocol = Literal["formation", "breakup", "A", "B", "C", "D", "trajectory"]
Direction = Literal["min", "max", "report"]
Status = Literal["completed"]
Horizon = Annotated[int, Field(ge=1, le=500, description="H1 в секундах, H2 в кадрах")]
Score = Literal[
    "precision",
    "recall",
    "f1",
    "ap",
    "fp_per_min",
    "q6_mae",
    "q6_end",
    "rg_error",
    "nn_error",
    "degree_error",
    "links",
    "position_error",
]


class Baseline(StrEnum):
    stationary = "stationary"
    constant_velocity = "constant_velocity"
    mean_velocity = "mean_velocity"


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True, allow_inf_nan=False)


Coordinate = Annotated[float, Field(strict=True, ge=-1e9, le=1e9)]


class Point(Schema):
    x: Coordinate
    y: Coordinate


class Prediction(Schema):
    x: float
    y: float


class Forecast(Schema):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "method": "constant_velocity",
                    "positions": [
                        {"x": 1, "y": 2},
                        {"x": 2, "y": 3},
                        {"x": 3, "y": 4},
                        {"x": 4, "y": 5},
                    ],
                    "horizon": 3,
                }
            ]
        }
    )
    method: Baseline = Field(examples=["constant_velocity"])
    positions: list[Point] = Field(
        min_length=1,
        max_length=500,
        description="История по времени, равный шаг",
        examples=[[{"x": 1, "y": 2}, {"x": 2, "y": 3}, {"x": 3, "y": 4}, {"x": 4, "y": 5}]],
    )
    horizon: Horizon = Field(strict=True, examples=[3])

    @model_validator(mode="after")
    def enough_history(self) -> Self:
        minimum = {Baseline.stationary: 1, Baseline.constant_velocity: 2, Baseline.mean_velocity: 4}
        if len(self.positions) < minimum[self.method]:
            raise ValueError(f"Для {self.method} нужно минимум {minimum[self.method]} точек")
        return self


class Run(Forecast):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    **{
                        "method": "constant_velocity",
                        "positions": [
                            {"x": 1, "y": 2},
                            {"x": 2, "y": 3},
                            {"x": 3, "y": 4},
                            {"x": 4, "y": 5},
                        ],
                        "horizon": 3,
                    },
                    "name": "Проверка скорости",
                    "reference": [{"x": 5, "y": 6}, {"x": 6, "y": 7}, {"x": 7, "y": 9}],
                }
            ]
        }
    )
    name: str = Field(min_length=1, max_length=100, pattern=r"\S", examples=["Проверка скорости"])
    reference: list[Point] = Field(
        min_length=1,
        max_length=500,
        description="Будущие координаты начиная с шага +1",
        examples=[[{"x": 5, "y": 6}, {"x": 6, "y": 7}, {"x": 7, "y": 9}]],
    )

    @model_validator(mode="after")
    def check_reference(self) -> Self:
        if len(self.reference) != self.horizon:
            raise ValueError("Длина эталона должна совпадать с горизонтом")
        return self


class Result(Schema):
    method: Baseline
    predictions: list[Prediction]
    unit: str = "единицы входных координат"


class MethodView(Schema):
    code: str
    name: str
    description: str
    computable: bool


class MetricView(Schema):
    name: str
    value: float | None
    unit: str
    direction: Direction


class Saved(Schema):
    features: str
    runs: int
    seeds: list[int] | None = None


class Summary(Schema):
    id: int
    name: str
    model: str
    hypothesis: Hypothesis
    dataset: str
    protocol: Protocol
    horizon: Horizon
    status: Status
    source: str
    created_at: datetime
    builtin: bool

    unit: Literal["с", "кадр"]


class Detail(Summary):
    config: Saved | Run
    metrics: list[MetricView]


class Page(Schema):
    total: int
    limit: int
    offset: int
    items: list[Summary]


class Rank(Schema):
    experiment_id: int
    model: str
    name: str
    features: str
    value: float


class Comparison(Schema):
    hypothesis: Hypothesis
    protocol: Protocol
    horizon: Horizon
    dataset: str
    metric: Score
    unit: str
    direction: Direction
    best: Rank
    ranking: list[Rank]


class Info(Schema):
    name: str
    version: str
    description: str
    H1: str
    H2: str
    models: list[str]
    metrics: list[str]


class Health(Schema):
    status: Literal["ok"] = "ok"


class Token(Schema):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class Error(Schema):
    detail: str
