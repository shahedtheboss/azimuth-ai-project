# Azimuth AI: engine + API + website in one container.
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY solar_designer ./solar_designer
COPY api ./api
COPY frontend ./frontend
# Hosts like Render set $PORT; 8000 when run locally.
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
