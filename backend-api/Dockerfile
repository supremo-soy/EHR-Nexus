FROM python:3.12-slim@sha256:a6e34c598f2467ed0e9a8d349809fcd8b5c603269512df273a0bb1784edc11b1
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_ENV=production UPLOAD_FOLDER=/data/uploads CLINICAL_MODEL_DIR=/app/models
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
COPY backend-api/requirements.lock.txt /app/requirements.lock.txt
RUN pip install --no-cache-dir -r requirements.lock.txt
COPY backend-api/app.py backend-api/ai_engine.py backend-api/firebase_config.py backend-api/worker.py backend-api/report_worker.py /app/backend-api/
COPY backend-api/routes /app/backend-api/routes/
COPY backend-api/services /app/backend-api/services/
COPY backend-api/utils /app/backend-api/utils/
COPY backend-api/assets /app/backend-api/assets/
COPY backend-api/config/payments.demo.json /app/backend-api/config/payments.demo.json
COPY backend-api/config/operations.local.json /app/backend-api/config/operations.local.json
COPY backend-api/config/subscription_plans.json /app/backend-api/config/subscription_plans.json
COPY clinical_core /app/clinical_core/
COPY Ai-System/models /app/models/
RUN useradd --uid 10001 --create-home ehr && mkdir -p /data/uploads && chown -R ehr:ehr /data
USER 10001
WORKDIR /app/backend-api
EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/v1/health',timeout=3)"
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--threads", "4", "--timeout", "120", "--access-logfile", "/dev/null", "app:app"]
