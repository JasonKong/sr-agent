# syntax=docker/dockerfile:1
# The CS console: a static build served by nginx. In place of the Vite dev server's proxy,
# nginx forwards /api to the agent API and adds its bearer token, so the page never sees the
# token (DESIGN.md section 7.6). The build context is this folder:
#   docker build packages/web
FROM node:22-alpine AS build
RUN corepack enable
WORKDIR /web
COPY package.json pnpm-lock.yaml ./
RUN --mount=type=cache,target=/root/.local/share/pnpm/store pnpm install --frozen-lockfile
COPY . ./
RUN pnpm build

FROM nginxinc/nginx-unprivileged:1.27-alpine
# Only these two variables are substituted into the template; nginx's own $variables stay.
ENV NGINX_ENVSUBST_FILTER='^(API_UPSTREAM|SRA_API_TOKEN)$'
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /web/dist /usr/share/nginx/html
EXPOSE 8080
