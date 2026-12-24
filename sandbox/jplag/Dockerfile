# eclipse-temurin:25-jdk-noble (JPlag อ่าน Java ด้วย javac ซึ่ง JRE ไม่มี)
FROM eclipse-temurin@sha256:4b8048a40721206a8880e8cd3a6a699fb3d94be4afb5c8ff587bbd8b303149a1
ADD --checksum=sha256:5f2c21e8b88ed77134effcb3a5a3ab13d188f6a3e16d401387f7479e92db9aa2 --chmod=444 \
    https://github.com/jplag/JPlag/releases/download/v6.3.0/jplag-6.3.0-jar-with-dependencies.jar /opt/jplag.jar
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin runner
USER 10001:10001
WORKDIR /work
