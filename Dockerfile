# syntax=docker/dockerfile:1
#
# Stage 1 compiles the BUFR decoders. This is the ONLY place gfortran/cmake
# exist; the final image below contains just Python and the compiled binaries.
FROM ubuntu:24.04 AS build

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential ca-certificates cmake gfortran git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY pipeline ./pipeline
RUN bash pipeline/build_bufr.sh

# Stage 2: runtime. No compiler, no Fortran sources needed to serve.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8000

RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 libgfortran5 ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . .
COPY --from=build /src/pipeline/bin ./pipeline/bin
COPY --from=build /src/pipeline/share ./pipeline/share
RUN rm -f pipeline/bin/*.exe

# Fail the image build (not the first refresh) if a decoder library is missing.
RUN ! ldd pipeline/bin/dump_obs | grep -q "not found" \
    && ! ldd pipeline/bin/dump_satwnd | grep -q "not found"

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python3 -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/status.json' % os.environ.get('PORT', '8000'), timeout=4)"

CMD ["python3", "server.py"]
