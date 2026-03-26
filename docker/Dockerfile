# Dockerfile for Sing-box VPN.
# Based on Alpine Linux.

# Stage 1: Get Sing-box Binary
FROM ghcr.io/sagernet/sing-box:latest AS fetcher

# Stage 2: Final Runtime
FROM alpine:latest

LABEL maintainer="Mirage Project"
LABEL description="High-End OpSec VPN Node"

# Install Essential Debug Tools & Security Dependencies
# - libcap: for setcap (to avoid running as root)
RUN apk add --no-cache \
    curl \
    bind-tools \
    iproute2 \
    openssl \
    jq \
    ca-certificates \
    tzdata \
    tini \
    libcap \
    iptables \
    python3

# Create unprivileged user
RUN addgroup -S mirage && adduser -S mirage -G mirage

# Copy binary
COPY --from=fetcher /usr/local/bin/sing-box /usr/local/bin/sing-box

# Grant capabilities to the binary so it can run as non-root
# cap_net_admin: for TUN interface
# cap_net_bind_service: for binding to port 443
RUN setcap 'cap_net_admin,cap_net_bind_service=+ep' /usr/local/bin/sing-box

# Setup environment
WORKDIR /etc/sing-box
RUN chown -R mirage:mirage /etc/sing-box

# Switch to non-root user
USER mirage

ENV CONFIG_PATH=/etc/sing-box/config.json

# Entrypoint via Tini for proper signal handling
ENTRYPOINT ["/sbin/tini", "--"]

# Default command
CMD ["sing-box", "run", "-c", "/etc/sing-box/config.json"]
