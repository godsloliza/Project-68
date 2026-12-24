# JPlag parses Java with javac, which the JRE image does not have.
FROM eclipse-temurin:25-jdk
ADD --checksum=sha256:5f2c21e8b88ed77134effcb3a5a3ab13d188f6a3e16d401387f7479e92db9aa2 --chmod=444 \
    https://github.com/jplag/JPlag/releases/download/v6.3.0/jplag-6.3.0-jar-with-dependencies.jar /opt/jplag.jar
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin runner
USER 10001:10001
WORKDIR /work
ENTRYPOINT ["java", "-Xmx768m", "--enable-native-access=ALL-UNNAMED", "-jar", "/opt/jplag.jar"]
