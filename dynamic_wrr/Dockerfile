
FROM python:3.12-slim

WORKDIR /app

COPY python-dependencies.txt .

RUN python -m pip install --no-cache-dir -r python-dependencies.txt

COPY dynamic_wrr/app.py ./app.py
COPY dynamic_wrr/resource_aware.py .
COPY dynamic_wrr/resource_monitor.py .

EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "app:app"]
