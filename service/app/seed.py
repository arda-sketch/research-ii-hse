import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import passwords
from app.catalog import H1, H2, METHODS, VERSION
from app.config import settings
from app.db import engine
from app.models import Experiment, Method, Metric, User
from app.schemas import Baseline, Saved


def seed(db: Session) -> None:
    cfg = settings()
    if not db.scalar(select(User).where(User.username == cfg.demo_user)):
        db.add(
            User(
                username=cfg.demo_user,
                password_hash=passwords.hash(cfg.demo_password.get_secret_value()),
            )
        )
    for code, (name, desc) in METHODS.items():
        db.merge(Method(code=code, name=name, description=desc, computable=code in set(Baseline)))
    db.flush()
    known = set(db.scalars(select(Experiment.seed_key)))
    for task, expected, cell in [("H1", H1, 14), ("H2", H2, 32)]:
        path = Path(__file__).resolve().parents[1] / "data" / f"{task}.json"
        header, *rows = json.loads(path.read_text(encoding="utf-8"))
        if set(header[4:]) != set(expected):
            raise ValueError("Неверный набор метрик")
        for protocol, horizon, method, features, *values in rows:
            key = f"{VERSION}:{task}:{protocol}:{horizon}:{method}:{features}"
            if key in known:
                continue
            config = Saved(
                features=features,
                runs={"A": 9, "B": 5, "C": 20, "D": 5}.get(protocol, 19),
                seeds=[11, 23, 47] if method.startswith("graph_") else None,
            )
            db.add(
                Experiment(
                    name=f"{METHODS[method][0]} · {features} · {protocol} · {horizon}",
                    hypothesis=task,
                    model=method,
                    config=config.model_dump(),
                    dataset=VERSION,
                    protocol=protocol,
                    horizon=horizon,
                    source=f"ML.ipynb [{cell}]",
                    builtin=True,
                    seed_key=key,
                    metrics=[
                        Metric(name=n, value=v) for n, v in zip(header[4:], values, strict=True)
                    ],
                )
            )
    db.commit()


if __name__ == "__main__":
    with Session(engine()) as db:
        seed(db)
