# Vendor Quotation Engine - Next.js dashboard
# docker build -t vqe-web --build-arg NEXT_PUBLIC_API_URL=http://localhost:8000 frontend/dashboard

# ---- 1. install dependencies ----
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

# ---- 2. build ----
FROM node:22-alpine AS build
WORKDIR /app
# The browser calls the API directly, so its URL is baked into the bundle at build time.
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL \
    NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

# ---- 3. run: only the standalone server, no source or dev dependencies ----
FROM node:22-alpine AS run
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0
RUN addgroup -S vqe && adduser -S vqe -G vqe
COPY --from=build --chown=vqe:vqe /app/.next/standalone ./
COPY --from=build --chown=vqe:vqe /app/.next/static ./.next/static
COPY --from=build --chown=vqe:vqe /app/public ./public
USER vqe
EXPOSE 3000
CMD ["node", "server.js"]
