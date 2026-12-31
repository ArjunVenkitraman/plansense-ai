# Runs the Vite development server. The production image comes with the live demo.
FROM node:22-alpine

# Vite writes small working files here, so the "node" user must own the folder.
WORKDIR /srv
RUN chown node:node /srv
USER node

COPY --chown=node:node package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY --chown=node:node . .

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
