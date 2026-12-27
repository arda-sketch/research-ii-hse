from math import hypot

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import schemas as s
from app.catalog import H1, H2, UNITS, VERSION
from app.models import Experiment, Method, Metric, User


def forward(body: s.Forecast) -> s.Result:
    history = [s.Prediction(x=p.x, y=p.y) for p in body.positions]
    points = []
    for _ in range(body.horizon):
        last = history[-1]
        if body.method == s.Baseline.stationary:
            point = last
        else:
            width = 3 if body.method == s.Baseline.mean_velocity else 1
            prev = history[-1 - width]
            point = s.Prediction(
                x=last.x + (last.x - prev.x) / width, y=last.y + (last.y - prev.y) / width
            )
        points.append(point)
        history.append(point)
    return s.Result(method=body.method, predictions=points)


def create(db: Session, user: User, body: s.Run) -> Experiment:
    predicted = forward(body).predictions
    errors = [hypot(p.x - q.x, p.y - q.y) for p, q in zip(predicted, body.reference, strict=True)]
    row = Experiment(
        name=body.name,
        hypothesis="H2",
        model=body.method,
        config=body.model_dump(mode="json"),
        dataset="user-v1",
        protocol="trajectory",
        horizon=body.horizon,
        source="POST /experiments",
        builtin=False,
        owner_id=user.id,
        metrics=[
            Metric(name="ade", value=sum(errors) / len(errors)),
            Metric(name="fde", value=errors[-1]),
        ],
    )
    db.add(row)
    db.commit()
    return row


def metrics(row: Experiment) -> list[s.MetricView]:
    return [
        s.MetricView(name=m.name, value=m.value, unit=UNITS[m.name][0], direction=UNITS[m.name][1])
        for m in row.metrics
    ]


def detail(row: Experiment) -> s.Detail:
    return s.Detail(
        **s.Summary.model_validate(row).model_dump(),
        config=s.Saved.model_validate(row.config)
        if row.builtin
        else s.Run.model_validate(row.config),
        metrics=metrics(row),
    )


def compare(
    db: Session, hypothesis: s.Hypothesis, protocol: s.Protocol, horizon: int, metric: s.Score
) -> s.Comparison:
    allowed, protocols, steps = (
        (H1, ("formation", "breakup"), (1, 3, 5))
        if hypothesis == "H1"
        else (H2, ("A", "B", "C", "D"), (1, 5, 10, 20, 50))
    )
    if metric not in allowed or protocol not in protocols or horizon not in steps:
        raise HTTPException(422, "Несовместимые гипотеза, протокол, горизонт или метрика")
    unit, direction = allowed[metric]
    order = Metric.value.asc() if direction == "min" else Metric.value.desc()
    query = (
        select(Experiment, Method.name, Metric.value)
        .join(Method, Experiment.model == Method.code)
        .join(Metric, Experiment.id == Metric.experiment_id)
        .where(
            Experiment.builtin.is_(True),
            Experiment.dataset == VERSION,
            Experiment.hypothesis == hypothesis,
            Experiment.protocol == protocol,
            Experiment.horizon == horizon,
            Metric.name == metric,
            Metric.value.is_not(None),
        )
        .order_by(order, Experiment.id)
    )
    ranking = [
        s.Rank(
            experiment_id=e.id,
            model=e.model,
            name=name,
            features=str(e.config["features"]),
            value=value,
        )
        for e, name, value in db.execute(query)
        if value is not None
    ]
    if not ranking:
        raise HTTPException(404, "Нет сопоставимых значений")
    return s.Comparison(
        hypothesis=hypothesis,
        protocol=protocol,
        horizon=horizon,
        dataset=VERSION,
        metric=metric,
        unit=unit,
        direction=direction,
        best=ranking[0],
        ranking=ranking,
    )
