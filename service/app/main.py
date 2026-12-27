from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Response
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError

from app import logic
from app import schemas as s
from app.auth import Author, login
from app.db import DB
from app.models import Experiment, Method

TITLE = "Swarmodroid Research API"
DESCRIPTION = """Сохранённые результаты Checkpoint 3 и прогнозы движения одного робота.
Для сравнения попробуйте H2, протокол B, q6_mae, 50 кадров или H1, breakup, f1, 5 секунд.
Для записи нажмите **Authorize**, введите DEMO_USER и DEMO_PASSWORD. Поля клиента оставьте пустыми.
Swagger получит JWT автоматически. Чтение публичное, включая введённые траектории."""
missing = {"model": s.Error, "description": "Эксперимент не найден"}
auth_error = {"model": s.Error, "description": "Требуется действующий JWT"}
app = FastAPI(
    title=TITLE,
    version="1.0.0",
    description=DESCRIPTION,
    openapi_tags=[
        {"name": "Сервис", "description": "Доступность и область исследования"},
        {"name": "Модели", "description": "Каталог, сравнение и прогноз"},
        {
            "name": "Эксперименты",
            "description": "Результаты из PostgreSQL и пользовательские расчёты",
        },
        {"name": "Доступ", "description": "OAuth2 Password и JWT"},
    ],
    responses={422: {"description": "Проверьте параметры, метод и длины траекторий"}},
)


@app.get(
    "/health",
    tags=["Сервис"],
    summary="Проверить API и PostgreSQL",
    responses={503: {"model": s.Error, "description": "База недоступна"}},
)
def health(db: DB) -> s.Health:
    """Выполняет SELECT 1 на текущем соединении."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Нет соединения с БД") from exc
    return s.Health()


@app.get("/info", tags=["Сервис"], summary="О проекте и гипотезах")
def info(db: DB) -> s.Info:
    """Задачи, методы каталога и основные метрики."""
    return s.Info(
        name=TITLE,
        version=app.version,
        description="Коллективная динамика роёв Swarmodroid",
        H1="Прогноз образования и распада мицеллы при известном состоянии. Сопоставление со статьёй предварительное.",
        H2="Перенос динамики на новые размеры роя. Q₆ описывает локальный порядок, N65 уже исследовался.",
        models=list(db.scalars(select(Method.name).order_by(Method.code))),
        metrics=["f1", "precision", "recall", "lead_seconds", "q6_mae", "links", "ade", "fde"],
    )


app.post(
    "/auth/login",
    tags=["Доступ"],
    summary="Получить JWT по логину и паролю",
    description="Передайте username и password как form-urlencoded. Для остальных запросов используйте Authorization: Bearer <JWT>.",
    responses={401: {"model": s.Error, "description": "Неверный логин или пароль"}},
)(login)


@app.get("/models", tags=["Модели"], summary="Посмотреть доступные методы")
def methods(db: DB) -> list[s.MethodView]:
    """computable=true означает поддержку /forward и создания эксперимента."""
    return [
        s.MethodView.model_validate(m) for m in db.scalars(select(Method).order_by(Method.code))
    ]


@app.get(
    "/models/compare",
    tags=["Модели"],
    summary="Сравнить методы на одних условиях",
    responses={404: {"model": s.Error, "description": "Нет результатов"}},
)
def compare(
    db: DB,
    hypothesis: Annotated[s.Hypothesis, Query(description="Исследовательская задача")],
    protocol: Annotated[
        s.Protocol, Query(description="H1 — formation или breakup. H2 — A, B, C или D")
    ],
    metric: Annotated[s.Score, Query(description="Например, f1 для H1 или q6_mae для H2")],
    horizon: s.Horizon,
) -> s.Comparison:
    """Сравниваются только встроенные записи одной версии. Пропуски исключаются.
    При равенстве первой идёт конфигурация с меньшим id. Остальные видны в ranking."""
    return logic.compare(db, hypothesis, protocol, horizon, metric)


@app.post(
    "/forward",
    tags=["Модели"],
    summary="Спрогнозировать траекторию",
    responses={
        200: {
            "content": {
                "application/json": {
                    "example": {
                        "method": "constant_velocity",
                        "predictions": [{"x": 5, "y": 6}, {"x": 6, "y": 7}, {"x": 7, "y": 8}],
                        "unit": "единицы входных координат",
                    }
                }
            }
        }
    },
)
def forward(body: s.Forecast) -> s.Result:
    """Покой требует одну точку, постоянная скорость две, средняя за три шага четыре.
    После старта используются предсказанные положения. Запрос не сохраняется."""
    return logic.forward(body)


@app.get("/experiments", tags=["Эксперименты"], summary="Найти эксперименты")
def experiments(
    db: DB,
    hypothesis: Annotated[
        s.Hypothesis | None, Query(description="H1 — мицеллы, H2 — перенос и траектории")
    ] = None,
    model: Annotated[str | None, Query(description="Код из /models")] = None,
    status: Annotated[
        s.Status | None, Query(description="Сохраняются только завершённые расчёты")
    ] = None,
    protocol: Annotated[
        s.Protocol | None, Query(description="formation / breakup, A–D или trajectory")
    ] = None,
    horizon: Annotated[s.Horizon | None, Query(description="Секунды для H1, кадры для H2")] = None,
    dataset: Annotated[str | None, Query(description="Версия из поля dataset")] = None,
    limit: Annotated[int, Query(ge=1, le=100, description="Размер страницы")] = 20,
    offset: Annotated[int, Query(ge=0, le=2147483647, description="Пропустить записей")] = 0,
) -> s.Page:
    """Все фильтры применяются совместно. total учитывает фильтры до пагинации."""
    query = select(Experiment)
    for col, value in [
        (Experiment.hypothesis, hypothesis),
        (Experiment.model, model),
        (Experiment.status, status),
        (Experiment.protocol, protocol),
        (Experiment.horizon, horizon),
        (Experiment.dataset, dataset),
    ]:
        if value is not None:
            query = query.where(col == value)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(query.order_by(Experiment.id).offset(offset).limit(limit))
    return s.Page(
        total=total, limit=limit, offset=offset, items=[s.Summary.model_validate(r) for r in items]
    )


def find(
    db: DB, id: Annotated[int, Path(ge=1, le=2147483647, description="ID из /experiments")]
) -> Experiment:
    row = db.get(Experiment, id)
    if row is None:
        raise HTTPException(404, "Эксперимент не найден")
    return row


Record = Annotated[Experiment, Depends(find)]


@app.get(
    "/experiments/{id}",
    tags=["Эксперименты"],
    summary="Посмотреть конфигурацию и результат",
    responses={404: missing},
)
def get_experiment(row: Record) -> s.Detail:
    """Возвращает условия, источник, время загрузки или расчёта и все метрики."""
    return logic.detail(row)


@app.get(
    "/experiments/{id}/metrics",
    tags=["Эксперименты"],
    summary="Получить метрики с единицами",
    responses={404: missing},
)
def get_metrics(row: Record) -> list[s.MetricView]:
    """Каждый горизонт хранится отдельной записью. null означает неопределённое значение."""
    return logic.metrics(row)


@app.post(
    "/experiments",
    tags=["Эксперименты"],
    summary="Рассчитать и сохранить ошибку прогноза",
    status_code=201,
    responses={401: auth_error},
)
def create(body: s.Run, db: DB, user: Author) -> s.Detail:
    """JWT. Вычисляет среднее расстояние до эталона (ADE) и расстояние на последнем кадре (FDE). Вход будет публичным."""
    return logic.detail(logic.create(db, user, body))


@app.delete(
    "/experiments/{id}",
    tags=["Эксперименты"],
    summary="Удалить свой эксперимент",
    status_code=204,
    responses={
        401: auth_error,
        403: {"model": s.Error, "description": "Встроенная или чужая запись"},
        404: missing,
    },
)
def delete(db: DB, user: Author, row: Record) -> Response:
    """JWT. Вместе с пользовательским расчётом удаляются его метрики."""
    if row.builtin or row.owner_id != user.id:
        raise HTTPException(403, "Нельзя удалять встроенные или чужие эксперименты")
    db.delete(row)
    db.commit()
    return Response(status_code=204)
