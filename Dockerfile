FROM rust:1-bookworm AS indexer-builder
WORKDIR /build
COPY rust/indexer/Cargo.toml rust/indexer/Cargo.lock ./
COPY rust/indexer/src ./src
RUN cargo build --release --locked

FROM debian:bookworm-slim
ENV PYTHONUNBUFFERED=1
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        ffmpeg \
        fonts-dejavu-core \
        gir1.2-gtk-3.0 \
        mpv \
        python3 \
        python3-gi \
        xdg-utils \
        yt-dlp \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /tmp/localflix-runtime
WORKDIR /opt/localflix
COPY . /opt/localflix
RUN mkdir -p /opt/localflix/rust/indexer/target/release
COPY --from=indexer-builder /build/target/release/localflix-indexer /opt/localflix/rust/indexer/target/release/localflix-indexer
LABEL org.opencontainers.image.source="https://github.com/fedyaahmed135-star/LocalFlix"
LABEL org.opencontainers.image.description="LocalFlix desktop video library"
CMD ["/usr/bin/python3", "/opt/localflix/app.py"]
