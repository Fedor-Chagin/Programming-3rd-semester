FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY shop ./shop
ENV PYTHONUNBUFFERED=1 BIND_HOST=0.0.0.0
