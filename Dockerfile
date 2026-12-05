# The fixer service for Lab 6. Built by `gcloud run deploy --source .`
# or once by the instructor with `gcloud builds submit`.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app \
    DEVFEST_RUNS_DIR=/tmp/runs \
    PORT=8080

WORKDIR /app
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin app

COPY deploy/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt pytest==9.2.0 \
    && rm /tmp/requirements.txt

COPY devfest_agent ./devfest_agent
COPY workshop ./workshop
COPY cloud ./cloud
COPY starter ./starter
COPY solutions ./solutions
COPY verifier ./verifier

USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn cloud.app:app --host 0.0.0.0 --port ${PORT}"]
