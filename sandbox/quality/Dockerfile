# eclipse-temurin:25-jdk-noble
FROM eclipse-temurin@sha256:4b8048a40721206a8880e8cd3a6a699fb3d94be4afb5c8ff587bbd8b303149a1 AS java
RUN jlink --add-modules java.se,jdk.unsupported,jdk.zipfs --strip-debug --no-header-files --no-man-pages --output /jre

# python:3.15-slim-trixie
FROM python@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a AS tools
ADD --checksum=sha256:fdd7fac9ac7658db5c045c6683438e08e3f524f9bad68ed7e898b96e3915b96e \
    https://github.com/astral-sh/ruff/releases/download/0.17.8/ruff-x86_64-unknown-linux-musl.tar.gz /tmp/ruff.tar.gz
ADD --checksum=sha256:14fbf34dbcb51e895e27c33898cd6d7e9d028b1cc22ae23a5e8b100f7538446e \
    https://github.com/pmd/pmd/releases/download/pmd_releases/7.30.0/pmd-dist-7.30.0-bin.zip /tmp/pmd.zip
# PMD มีตัวอ่านกว่า 30 ภาษา เก็บเฉพาะส่วนที่ Java ใช้
RUN mkdir -p /opt/pmd/lib /opt/ruff && tar -xzf /tmp/ruff.tar.gz -C /opt/ruff --strip-components=1 \
    && python -m zipfile -e /tmp/pmd.zip /tmp && cd /tmp/pmd-bin-7.30.0 && cp LICENSE /opt/pmd/ && cd lib \
    && cp pmd-core-* pmd-java-* pmd-cli-* Saxon-HE-* antlr4-runtime-* asm-* checker-qual-* commons-* gson-2* \
          jline-* jspecify-* nice-xml-messages-* pcollections-* picocli-* progressbar-* slf4j-* jul-to-slf4j-* \
          xmlresolver-* /opt/pmd/lib/

# python:3.15-slim-trixie
FROM python@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
RUN apt-get update && apt-get install -y --no-install-recommends cppcheck=2.17.1-2 && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --create-home --shell /usr/sbin/nologin runner
COPY --from=java /jre /opt/jre
COPY --from=tools /opt/ruff /opt/pmd /opt/tools/
COPY --chmod=644 pmd.xml /opt/oj/pmd.xml
RUN chmod -R a+rX /opt
ENV PATH=/opt/tools:/opt/jre/bin:$PATH TMPDIR=/work
USER 10001:10001
WORKDIR /work
