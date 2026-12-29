FROM node:24-alpine AS build
WORKDIR /repo
COPY package.json package-lock.json ./
COPY apps/web/package.json apps/web/
COPY packages/api-client/ packages/api-client/
COPY packages/exercise-3d/package.json packages/exercise-3d/
RUN npm ci --workspace @gymee/web --include-workspace-root
COPY apps/web/ apps/web/
# The 3D player's source only: its model downloads and build scripts stay out of the image.
COPY packages/exercise-3d/src/ packages/exercise-3d/src/
ARG API_INTERNAL_URL=http://api:8000
# Shown on the public home page and in the privacy notice; empty hides it. Fixed at build time.
ARG NEXT_PUBLIC_SUPPORT_EMAIL=
ENV API_INTERNAL_URL=$API_INTERNAL_URL NEXT_PUBLIC_SUPPORT_EMAIL=$NEXT_PUBLIC_SUPPORT_EMAIL NEXT_TELEMETRY_DISABLED=1
RUN npm run build --workspace @gymee/web

FROM node:24-alpine
WORKDIR /app
ENV NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0 NEXT_TELEMETRY_DISABLED=1
COPY --from=build /repo/apps/web/.next/standalone ./
COPY --from=build /repo/apps/web/.next/static ./apps/web/.next/static
COPY --from=build /repo/apps/web/public ./apps/web/public
USER node
EXPOSE 3000
CMD ["node", "apps/web/server.js"]
