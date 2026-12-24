# context คือโฟลเดอร์หลักของโปรเจกต์
FROM docker@sha256:cc8dfc3346c62e18fef4a763004e6a4a09edbe23c2796b5a531bc416fea27439 AS docker-cli

# python:3.15-slim-trixie ตัวเดียวกับ sandbox
FROM python@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a AS api
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin app \
    && install -d -o app -g app -m 700 /data
WORKDIR /srv/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir --only-binary :all: -r requirements.txt && pip uninstall -y pip
COPY backend/ ./
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 STORAGE_DIR=/data
USER app
EXPOSE 8000
# proxy-headers เชื่อได้เพราะพอร์ตนี้เปิดให้ web ในเครือข่ายภายในเท่านั้น
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-server-header"]

# ตัวตรวจเรียก Docker ของเครื่องผ่าน socket จึงมีสิทธิ์เท่าผู้ดูแลเครื่อง ดู docs/deploy.md
FROM api AS worker
COPY --from=docker-cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker-cli /usr/local/libexec/docker/cli-plugins/docker-buildx /usr/local/libexec/docker/cli-plugins/docker-buildx
COPY sandbox/ /srv/sandbox/
CMD ["python", "-m", "worker"]
