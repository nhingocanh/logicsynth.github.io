FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY logicsynth ./logicsynth
COPY logicsynth_api ./logicsynth_api
COPY backend ./backend
COPY benchmarks ./benchmarks
COPY --from=frontend /build/dist ./frontend/dist
EXPOSE 8000
CMD ["uvicorn","backend.main:app","--host","0.0.0.0","--port","8000"]
