FROM python:3.12-slim
RUN pip install --no-cache-dir uv==0.13.1
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/srv/.venv/bin:$PATH"
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-cache --no-python-downloads && useradd --uid 10001 --create-home api
COPY alembic.ini ./
COPY migrations migrations
COPY app app
COPY data data
USER api
EXPOSE 8000
CMD ["sh","-ec","alembic upgrade head && python -m app.seed && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
