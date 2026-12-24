# python:3.15-slim-trixie
FROM python@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin runner
ENV PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
WORKDIR /work
