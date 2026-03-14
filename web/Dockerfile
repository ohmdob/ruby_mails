# Stage 1: Dependencies
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --only=production

# Stage 2: Build
FROM node:22-alpine AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# Stage 3: Production
FROM node:22-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production

# Install Python for sync script
RUN apk add --no-cache python3 py3-pip py3-virtualenv

# Create virtual environment for sync
RUN python3 -m venv /opt/venv
RUN /opt/venv/bin/pip install --no-cache-dir supabase python-dateutil

RUN addgroup --system --gid 1001 nodejs && \
    adduser --system --uid 1001 nextjs

COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static

# Copy sync script
COPY sync_mails.py /opt/mail-sync/sync_mails.py
RUN chown -R nextjs:nodejs /opt/mail-sync /opt/venv

USER nextjs
EXPOSE 3000
ENV PORT=3000
ENV HOSTNAME="0.0.0.0"

CMD ["node", "server.js"]
