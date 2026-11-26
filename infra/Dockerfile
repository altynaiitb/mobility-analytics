FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir ".[services]"
ENV PYTHONUNBUFFERED=1 GX_ANALYTICS_ENABLED=false
CMD ["python", "-m", "mobility_services.weather_sync.job"]
