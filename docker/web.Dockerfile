# Web image.
#   dev  - Vite dev server; source bind-mounted at /app by compose; /api proxied to the api service
#   prod - built SPA served by nginx, which also proxies /api to the api service
FROM node:24-slim AS deps
WORKDIR /app
RUN chown node:node /app
USER node
COPY --chown=node:node package.json package-lock.json ./
# postinstall installs the isolated OpenAPI type generator (see tools/openapi/package.json).
COPY --chown=node:node tools/openapi/package.json tools/openapi/package-lock.json tools/openapi/
RUN npm ci

# The repo is bind-mounted at /app/repo; packages resolve upward to the image's /app/node_modules,
# so nothing is ever created inside the host checkout (no root-owned node_modules mount point).
FROM deps AS dev
WORKDIR /app/repo
ENV VITE_CACHE_DIR=/app/.vite
EXPOSE 5173
CMD ["node", "/app/node_modules/vite/bin/vite.js", "--host", "0.0.0.0", "--port", "5173"]

FROM deps AS build
COPY --chown=node:node . .
RUN npm run build

FROM nginx:stable-alpine AS prod
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
