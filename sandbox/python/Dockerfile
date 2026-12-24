FROM python:3.14-slim-trixie
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin runner
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=0
USER 10001:10001
WORKDIR /work
