FROM node:24.24.0-alpine3.25@sha256:deb5d6677935319519001805859a80efb24b45a7e9e291f574809f3b938eba6f
LABEL org.opencontainers.image.source="https://github.com/Ephemeral6/OpenSciLang" \
      org.opencontainers.image.title="OpenSciLang MCP" \
      org.opencontainers.image.version="0.2.0" \
      org.opencontainers.image.licenses="Apache-2.0"

# The plugin carries the released MCPB payload, including the runtime libraries.
WORKDIR /opt/openscilang
COPY plugins/openscilang/LICENSE ./
COPY plugins/openscilang/licenses/*.txt ./licenses/
COPY plugins/openscilang/server/index.cjs ./server/
COPY plugins/openscilang/casebook/sources-en.jsonl plugins/openscilang/casebook/sources-zh.jsonl ./casebook/
USER node
ENTRYPOINT ["node", "/opt/openscilang/server/index.cjs"]
