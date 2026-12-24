FROM node:24-bookworm-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN VITE_DEMO=1 npm run build

FROM python:3.13-slim
WORKDIR /opt/hema/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY backend/demo.py .
COPY --from=web /web/dist ../frontend/dist
ENV HEMA_CONTAINER=1 PYTHONDONTWRITEBYTECODE=1
USER 65532:65532
EXPOSE 18763
CMD ["python", "demo.py"]
