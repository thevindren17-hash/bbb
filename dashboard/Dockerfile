# Multi-stage build: the final image only contains the standalone output
# (Next's minimal server.js + the node_modules subset it actually needs),
# not the full build toolchain or source tree - keeps the Cloud Run image
# small and startup fast.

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

# Next's standalone server runs best as a non-root user.
RUN addgroup --system --gid 1001 nodejs \
    && adduser --system --uid 1001 nextjs

COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static

USER nextjs

# Cloud Run sets $PORT; Next's standalone server.js reads it directly.
ENV PORT=8080
EXPOSE 8080

CMD ["node", "server.js"]
