# eclipse-temurin:25-jdk-noble
FROM eclipse-temurin@sha256:4b8048a40721206a8880e8cd3a6a699fb3d94be4afb5c8ff587bbd8b303149a1
COPY Build.java /opt/oj/
RUN mkdir /opt/oj/empty && javac -d /opt/oj /opt/oj/Build.java && chmod -R a+rX /opt/oj \
    && useradd --uid 10001 --create-home --shell /usr/sbin/nologin runner
USER 10001:10001
WORKDIR /work
