FROM python:3.13-slim

RUN pip install --no-cache-dir uv==0.11.32

WORKDIR /srv
ENV PYTHONUNBUFFERED=1 PATH="/srv/.venv/bin:$PATH"

# Install packages first. Docker reuses this step until the lock file changes.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev --no-cache

COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app

# Uploaded files live here. The "plansense" user must own the folder to write to it.
RUN useradd --system plansense && mkdir uploads && chown plansense uploads
USER plansense

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
