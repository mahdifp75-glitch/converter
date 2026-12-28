FROM python:3.12-slim
RUN apt-get update && apt-get install -y ffmpeg curl
COPY app.py .
CMD ["python", "-u", "app.py"]
