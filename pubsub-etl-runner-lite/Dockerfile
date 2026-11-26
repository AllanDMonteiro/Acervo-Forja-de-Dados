FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY runner ./runner
ENV PYTHONUNBUFFERED=1 PORT=8080
CMD exec gunicorn -b :$PORT -w 1 --threads 8 --timeout 900 runner.app:app
