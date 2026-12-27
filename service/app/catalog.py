from app.schemas import Direction

VERSION = "cp3-41319dfd"
METHODS = {
    "logit": ("Logistic Regression", "H1, логистическая регрессия"),
    "knn_classifier": ("KNN Classifier", "H1, классификация по соседям"),
    "pm_trend": ("Тренд Pₘ", "H1, значение и изменение параметра мицеллизации"),
    "frequency": ("Частота", "H1, частота положительных окон на train"),
    "age": ("Возраст", "H1, вероятность распада по возрасту структуры"),
    "immediate": ("Сразу", "H1, сигнал при первом наблюдении мицеллы"),
    "stationary": ("Покой", "H2, сохранить последнее положение"),
    "constant_velocity": ("Постоянная скорость", "H2, повторять последний шаг"),
    "mean_velocity": ("Средняя скорость", "H2, пересчитывать среднее трёх последних шагов"),
    "ridge": ("Ridge", "H2, линейная регрессия с регуляризацией"),
    "knn": ("KNN", "H2, регрессия по соседям"),
    "graph_local": ("Graph Local", "H2, обмен сообщениями между шестью соседями"),
    "graph_global": ("Graph + Global", "H2, граф с контекстом роя"),
}
H1: dict[str, tuple[str, Direction]] = {
    "f1": ("доля", "max"),
    "precision": ("доля", "max"),
    "recall": ("доля", "max"),
    "ap": ("доля", "max"),
    "lead_seconds": ("с", "report"),
    "fp_per_min": ("1/мин", "min"),
    "tp": ("события", "report"),
    "fp": ("тревоги", "report"),
    "fn": ("события", "report"),
    "ap_folds": ("разбиения", "report"),
}
H2: dict[str, tuple[str, Direction]] = {
    "q6_mae": ("безразмерная", "min"),
    "q6_end": ("безразмерная", "min"),
    "rg_error": ("d₀", "min"),
    "nn_error": ("d₀", "min"),
    "degree_error": ("соседи", "min"),
    "links": ("доля", "max"),
    "position_error": ("ед. трекера", "min"),
}
UNITS = {**H1, **H2, "ade": ("ед. координат", "min"), "fde": ("ед. координат", "min")}
