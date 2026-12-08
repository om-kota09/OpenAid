# OpenAid staging on Cloud Run: API and web app in one container (D-034).
# Build from the repository root:  gcloud builds submit --config deploy/cloudrun/cloudbuild.yaml
FROM node:22-slim AS web
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /repo/apps/web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci
WORKDIR /repo
COPY packages ./packages
COPY apps/web ./apps/web
WORKDIR /repo/apps/web
# The /api proxy is baked in at build time: the API listens inside the same container.
ENV API_ORIGIN=http://127.0.0.1:8000
RUN mkdir -p public && npm run build && rm -rf .next/cache && npm prune --omit=dev

FROM node:22-slim AS node

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 \
    API_ORIGIN=http://127.0.0.1:8000
COPY --from=node /usr/local/bin/node /usr/local/bin/node
WORKDIR /app/api
COPY apps/api/requirements.lock ./
RUN pip install -r requirements.lock
COPY apps/api/ ./
RUN pip install --no-deps . && rm -rf build
# uvicorn imports the app from /app/api, which the runtime user cannot write to, so without this
# every cold start would compile the API's Python again.
RUN python -m compileall -q /app/api/openaid_api /app/api/migrations
COPY data/fixtures/demo.json /app/data/demo.json
COPY data/real/chicagoland.json /app/data/real.json
WORKDIR /app/web
COPY --from=web /repo/apps/web/package.json /repo/apps/web/next.config.mjs ./
COPY --from=web /repo/apps/web/node_modules ./node_modules
COPY --from=web /repo/apps/web/.next ./.next
COPY --from=web /repo/apps/web/public ./public
COPY deploy/cloudrun/start.sh /app/start.sh
# Strip Windows line endings in case the build context came from a Windows checkout.
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin openaid \
    && sed -i 's/\r$//' /app/start.sh && chmod 755 /app/start.sh
USER openaid
EXPOSE 8080
CMD ["/app/start.sh"]
