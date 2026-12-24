FROM debian:trixie-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends gcc g++ libc6-dev \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --create-home --shell /usr/sbin/nologin runner
ENV TMPDIR=/work
USER 10001:10001
WORKDIR /work
