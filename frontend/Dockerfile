FROM node:20-alpine

WORKDIR /app

COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install

COPY frontend/public ./public
COPY frontend/src ./src

EXPOSE 3000

CMD ["npm", "start"]
