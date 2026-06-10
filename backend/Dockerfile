FROM python:3.12-slim

WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ /app/backend/
COPY site/ /app/site/

# single worker on purpose — booking conflict checks rely on one process
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
