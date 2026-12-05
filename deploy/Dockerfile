FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin app

COPY deploy/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

COPY pyproject.toml README.md ./
COPY devfest_agent ./devfest_agent
COPY agents ./agents
RUN pip install --no-cache-dir --no-deps .

USER app

# Cloud Run reaches the container on 0.0.0.0. The process still checks the
# bearer token, and the service is deployed without public invoker access.
ENV A2A_BIND_HOST=0.0.0.0 \
    A2A_ALLOW_NONLOCAL_BIND=1 \
    PORT=8080

EXPOSE 8080

CMD ["python", "-m", "devfest_agent.a2a_server"]
