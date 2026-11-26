# Imagem única "engine": cada Cloud Run Job muda só FLOW_CONFIG_PATH e os secrets
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY adflow ./adflow
COPY configs ./configs
ENV PYTHONUNBUFFERED=1 SINK=bq
ENTRYPOINT ["python", "-m", "adflow.cli"]
