# OpenAid web app. Build from the repository root:
#   docker build -f apps/web/Dockerfile --build-arg API_ORIGIN=http://api:8000 -t openaid-web .
# API_ORIGIN is baked into the /api proxy at build time and read again at runtime by server components.
FROM node:22-slim AS build
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /repo/apps/web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci
WORKDIR /repo
COPY packages ./packages
COPY apps/web ./apps/web
WORKDIR /repo/apps/web
ARG API_ORIGIN=http://api:8000
ENV API_ORIGIN=${API_ORIGIN}
RUN mkdir -p public && npm run build && rm -rf .next/cache

FROM node:22-slim
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
WORKDIR /app
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force
COPY --from=build /repo/apps/web/.next ./.next
COPY --from=build /repo/apps/web/public ./public
COPY --from=build /repo/apps/web/next.config.mjs ./
ARG API_ORIGIN=http://api:8000
ENV API_ORIGIN=${API_ORIGIN}
USER node
EXPOSE 3000
# Any response below 500 means the server is up (a staging gate answers 401).
HEALTHCHECK --interval=15s --timeout=5s --start-period=15s --retries=3 \
  CMD ["node", "-e", "fetch('http://127.0.0.1:3000/en').then(r=>process.exit(r.status<500?0:1)).catch(()=>process.exit(1))"]
CMD ["node_modules/.bin/next", "start", "-p", "3000"]
