import time

import jwt
import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Experiment, Metric, User
from app.seed import seed

P = [{"x": x, "y": 0} for x in [0, 0, 0, 3]]
RUN = {
    "name": "Test",
    "method": "constant_velocity",
    "positions": P,
    "horizon": 2,
    "reference": [{"x": 6, "y": 0}, {"x": 12, "y": 4}],
}
COMPARE = {"hypothesis": "H2", "protocol": "B", "horizon": 50, "metric": "q6_mae"}


def test_docs(client):
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    assert schema["paths"]["/experiments"]["post"]["security"]
    assert client.get("/info").json()["version"] == "1.0.0"
    assert client.get("/health").json() == {"status": "ok"}
    assert len([m for m in client.get("/models").json() if m["computable"]]) == 3


def test_outage(client, monkeypatch):
    def offline(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, RuntimeError())

    monkeypatch.setattr(Session, "execute", offline)
    assert client.get("/health").status_code == 503


def test_catalog(client):
    page = client.get("/experiments?limit=1&offset=2").json()
    assert page["total"] == 338 and len(page["items"]) == 1
    assert page["items"][0]["id"] == 3
    params = {**COMPARE, "model": "graph_local", "status": "completed"}
    params.pop("metric")
    found = client.get("/experiments", params=params).json()
    assert found["total"] == 1
    url = "/experiments/" + str(found["items"][0]["id"])
    detail = client.get(url).json()
    assert detail["config"]["seeds"] == [11, 23, 47]
    assert detail["unit"] == "кадр"
    assert client.get(url + "/metrics").json() == detail["metrics"]


@pytest.mark.parametrize(
    "protocol,expected",
    [("formation", {"pm_trend": 0.2}), ("breakup", {"logit": 0.6364, "knn_classifier": 0.5926})],
)
def test_event_scores(client, protocol, expected):
    data = client.get(
        f"/models/compare?hypothesis=H1&protocol={protocol}&metric=f1&horizon=5"
    ).json()
    assert data["direction"] == "max"
    assert data["best"] == data["ranking"][0]
    for code, score in expected.items():
        assert any(
            r["model"] == code and r["features"] in ["G+L", "P"] and r["value"] == score
            for r in data["ranking"]
        )


def test_rollout_scores(client):
    data = client.get("/models/compare", params=COMPARE).json()
    assert data["direction"] == "min"
    scores = {r["model"]: r["value"] for r in data["ranking"]}
    values = [r["value"] for r in data["ranking"]]
    assert values == sorted(values)
    assert data["best"]["value"] == 0.01742
    assert {
        ("graph_local", 0.02025),
        ("graph_global", 0.02212),
        ("stationary", 0.01745),
        ("constant_velocity", 0.05066),
    } <= set(scores.items())


@pytest.mark.parametrize("url", ["/experiments/9999", "/experiments/9999/metrics"])
def test_missing(client, url):
    assert client.get(url).status_code == 404


@pytest.mark.parametrize(
    "url",
    [
        "/experiments?limit=101",
        "/experiments?offset=-1",
        "/experiments?horizon=0",
        "/models/compare?hypothesis=H2&protocol=B&metric=f1&horizon=50",
        "/models/compare?hypothesis=H2&protocol=trajectory&metric=q6_mae&horizon=50",
    ],
)
def test_query_validation(client, url):
    assert client.get(url).status_code == 422


@pytest.mark.parametrize(
    "method,expected",
    [("stationary", [3, 3]), ("constant_velocity", [6, 9]), ("mean_velocity", [4, 4 + 4 / 3])],
)
def test_forward(client, method, expected):
    data = client.post("/forward", json={"method": method, "positions": P, "horizon": 2}).json()
    assert [p["x"] for p in data["predictions"]] == pytest.approx(expected)


@pytest.mark.parametrize(
    "bad",
    [
        {"method": "graph_local"},
        {"positions": P[:1]},
        {"reference": []},
        {"horizon": 501},
        {"metrics": []},
        {"positions": [{"x": 1, "y": False}] * 2},
    ],
)
def test_invalid_run(client, auth, bad):
    assert client.post("/experiments", json={**RUN, **bad}, headers=auth).status_code == 422


def test_no_credentials(client):
    assert (
        client.post("/auth/login", data={"username": "tester", "password": "wrong"}).status_code
        == 401
    )
    assert client.post("/experiments", json=RUN).status_code == 401
    assert client.delete("/experiments/1").status_code == 401


@pytest.mark.parametrize("kind", ["expired", "wrong_key", "missing_exp", "garbage"])
def test_jwt(client, kind):
    secret = settings().jwt_secret.get_secret_value()
    payload = {"sub": "1", "exp": int(time.time()) + (-60 if kind == "expired" else 60)}
    if kind == "missing_exp":
        payload.pop("exp")
    value = jwt.encode(payload, secret + "x" if kind == "wrong_key" else secret, algorithm="HS256")
    if kind == "garbage":
        value = "bad"
    assert (
        client.delete("/experiments/1", headers={"Authorization": "Bearer " + value}).status_code
        == 401
    )


def test_lifecycle(client, auth):
    assert client.delete("/experiments/1", headers=auth).status_code == 403
    response = client.post("/experiments", json=RUN, headers=auth)
    assert response.status_code == 201
    url = "/experiments/" + str(response.json()["id"])
    result = client.get(url).json()
    assert not result["builtin"] and result["config"] == RUN
    assert {m["name"]: m["value"] for m in client.get(url + "/metrics").json()} == {
        "ade": 2.5,
        "fde": 5,
    }
    assert client.delete(url, headers=auth).status_code == 204
    assert client.delete(url, headers=auth).status_code == 404


def test_other_owner(client, auth, database):
    with Session(database) as db:
        db.add(User(username="second", password_hash=db.scalar(select(User.password_hash))))
        db.commit()
    token = client.post(
        "/auth/login",
        data={"username": "second", "password": settings().demo_password.get_secret_value()},
    ).json()["access_token"]
    key = client.post("/experiments", json=RUN, headers=auth).json()["id"]
    assert (
        client.delete(
            f"/experiments/{key}", headers={"Authorization": "Bearer " + token}
        ).status_code
        == 403
    )


def test_seed(database):
    with Session(database) as db:

        def counts():
            return [
                db.scalar(select(func.count()).select_from(table))
                for table in (Experiment, Metric, User)
            ]

        before = counts()
        seed(db)
        assert before == counts()
