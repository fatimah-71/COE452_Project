
FROM python:3.12-slim

WORKDIR /app

COPY python-dependencies.txt .

RUN python -m pip install --no-cache-dir -r python-dependencies.txt

COPY fixed_wrr/app.py ./app.py
COPY fixed_wrr/weighted_round_robin.py .

EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "app:app"]
