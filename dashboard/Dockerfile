# Ships the full production node_modules + .next build output and runs
# `next start`, rather than Next's `output: "standalone"` auto-trace -
# that trace silently produced an incomplete copy of
# @google-cloud/cloud-sql-connector, breaking its connection at runtime.
# Bigger image, but correct.

FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:22-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:22-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production

RUN addgroup --system --gid 1001 nodejs \
    && adduser --system --uid 1001 nextjs

COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/package.json ./package.json
COPY --from=builder /app/next.config.ts ./next.config.ts
COPY --from=builder --chown=nextjs:nodejs /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/.next ./.next

USER nextjs

ENV PORT=8080
EXPOSE 8080

CMD ["sh", "-c", "npx next start -p $PORT -H 0.0.0.0"]
