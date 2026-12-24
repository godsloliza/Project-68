# gcc:16-trixie
FROM gcc@sha256:e2338072078aed0635b9e06de17d9fe2692adbd6d86515523e9f7cb635dc2e34
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin runner
ENV TMPDIR=/work
USER 10001:10001
WORKDIR /work
