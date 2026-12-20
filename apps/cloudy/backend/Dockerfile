FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 EARTH_IN_DIR=/app/earth-in CLOUDY_PREVIEW_MODE=live CLOUDY_EXPECT_PRIVATE_SPACE=1 CLOUDY_API_ONLY=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch feat/earth-agent-source-readiness https://github.com/ravi3594444/earth-in.git /tmp/earth-checkout \
 && git -C /tmp/earth-checkout fetch --depth 1 origin d1574cbf4df7462565530a1c756cf992d20e42708d24f4374b84f9e8398b4652 \
 && mkdir earth-in && git -C /tmp/earth-checkout archive FETCH_HEAD | tar -x -C earth-in \
 && rm -rf /tmp/earth-checkout
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt -r earth-in/requirements.txt && useradd -m -u 1000 cloudy
COPY cloudy ./cloudy
USER 1000
ENV HOME=/home/cloudy
EXPOSE 7860
CMD ["python","-m","uvicorn","cloudy.web:app","--host","0.0.0.0","--port","7860","--no-access-log"]
