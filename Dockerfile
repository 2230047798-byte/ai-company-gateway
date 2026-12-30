FROM debian:bookworm-slim

ARG AGENT2API_VERSION=v3.7.4
ARG AGENT2API_SHA256=a00d3fd9f744703f41ba4dd7cd38712d95139bec7dba50b8d23a6bebe0aa4ef5

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ca-certificates python3 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
RUN curl -fsSL -o /tmp/agent2api.tar.gz \
      "https://github.com/aimod-cc/Agent2API/releases/download/${AGENT2API_VERSION}/agent2api-server-linux-amd64.tar.gz" \
 && echo "${AGENT2API_SHA256}  /tmp/agent2api.tar.gz" | sha256sum -c - \
 && tar -xzf /tmp/agent2api.tar.gz -C /app \
 && rm /tmp/agent2api.tar.gz \
 && chmod +x /app/agent2api-server

COPY bootstrap.py entrypoint.sh /app/
RUN chmod +x /app/entrypoint.sh

EXPOSE 3065
ENTRYPOINT ["/app/entrypoint.sh"]
