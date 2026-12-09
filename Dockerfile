FROM python:3.12-slim-bookworm
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY harness harness
COPY migrations migrations
COPY tests tests
COPY alembic.ini .
CMD ["uvicorn","harness.api:app","--host","0.0.0.0","--port","8000"]
