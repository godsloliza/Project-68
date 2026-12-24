# python:3.15-slim-trixie
FROM python@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
COPY requirements.txt /tmp/requirements.txt
RUN apt-get update && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir --only-binary :all: -r /tmp/requirements.txt \
    && useradd --uid 10001 --create-home --shell /usr/sbin/nologin runner \
    && mkdir /opt/oj
COPY --chmod=644 render.py report.css *.woff2 OFL.txt /opt/oj/
ENV PYTHONDONTWRITEBYTECODE=1 XDG_CACHE_HOME=/work/.cache
USER 10001:10001
WORKDIR /work
