FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    POETRY_VIRTUALENVS_CREATE=false \
    POETRY_NO_INTERACTION=1

WORKDIR /app
RUN pip install --no-cache-dir "poetry>=1.8,<3"

COPY pyproject.toml poetry.lock* ./
RUN poetry install --only main --no-root

COPY . .
EXPOSE 8080
CMD ["python", "-m", "ushka_web"]
