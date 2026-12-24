# mcr.microsoft.com/dotnet/sdk:10.0.405-noble
FROM mcr.microsoft.com/dotnet/sdk@sha256:20ea3ff66cb468380b277c332b64cf816a385e44179a11f43fbd9385de4b0f60 AS sdk
# เอาเฉพาะตัวคอมไพล์ ไลบรารีอ้างอิง และ analyzer ไม่มี MSBuild หรือ NuGet ใน image ที่ใช้จริง
RUN mkdir -p /oj && cd /usr/share/dotnet && cp -r sdk/*/Roslyn/bincore /oj/csc \
    && mkdir /oj/ref /oj/analyzers && cp packs/Microsoft.NETCore.App.Ref/*/ref/net10.0/*.dll /oj/ref/ \
    && cp sdk/*/Sdks/Microsoft.NET.Sdk/analyzers/Microsoft.CodeAnalysis.NetAnalyzers.dll \
          sdk/*/Sdks/Microsoft.NET.Sdk/analyzers/Microsoft.CodeAnalysis.CSharp.NetAnalyzers.dll /oj/analyzers/ \
    && rm -rf /oj/csc/*/ /oj/csc/VBCS* /oj/csc/vbc* && ls /oj/ref/*.dll | sed 's/^\/oj/-r:\/opt\/oj/' > /oj/refs.rsp

# mcr.microsoft.com/dotnet/runtime-deps:10.0.16-noble
FROM mcr.microsoft.com/dotnet/runtime-deps@sha256:14ef568e29509363c849d0817d7cce71220d0c8b14d30911546320c956c09329
COPY --from=sdk /usr/share/dotnet/dotnet /usr/share/dotnet/LICENSE.txt /usr/share/dotnet/ThirdPartyNotices.txt /usr/share/dotnet/
COPY --from=sdk /usr/share/dotnet/host /usr/share/dotnet/host
COPY --from=sdk /usr/share/dotnet/shared/Microsoft.NETCore.App /usr/share/dotnet/shared/Microsoft.NETCore.App
COPY --from=sdk /oj /opt/oj
COPY Usings.cs runtimeconfig.json quality.editorconfig /opt/oj/
RUN ln -s /usr/share/dotnet/dotnet /usr/bin/dotnet && chmod -R a+rX /opt/oj \
    && useradd --uid 10001 --create-home --shell /usr/sbin/nologin runner
# W^X ต้องใช้หน่วยความจำร่วมซึ่ง sandbox ปิดไว้ และช่องทาง diagnostics ต้องเขียน /tmp
ENV DOTNET_EnableDiagnostics=0 DOTNET_EnableWriteXorExecute=0 DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 \
    DOTNET_TieredPGO=0 DOTNET_gcServer=0 DOTNET_gcConcurrent=0 TMPDIR=/work
USER 10001:10001
WORKDIR /work
