# Live price server image for Fly.io (see live/SETUP.md). Small: python slim + websocket-client.
FROM python:3.12-slim
WORKDIR /app/live
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY live.py page.html sw.js ./
COPY icons ./icons
ENV PORT=8080 GIT_PULL=0 PYTHONUNBUFFERED=1 TZ=Asia/Kolkata
CMD ["python", "-u", "live.py"]
