FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml .
COPY app app
COPY seeds seeds
COPY migrations migrations
COPY tests/golden tests/golden
RUN python -m pip install --no-cache-dir . && useradd --create-home daymark
USER daymark
EXPOSE 8000
CMD ["sh","-c","exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
