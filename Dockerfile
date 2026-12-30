FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DB_PATH=/data/studio.db
RUN groupadd -g 10001 studio && useradd -u 10001 -g studio -m studio && mkdir /data && chown studio:studio /data
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
USER studio
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
