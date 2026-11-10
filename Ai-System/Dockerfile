FROM python:3.12-slim@sha256:a6e34c598f2467ed0e9a8d349809fcd8b5c603269512df273a0bb1784edc11b1
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_ENV=production CLINICAL_MODEL_DIR=/app/models
WORKDIR /app
COPY Ai-System/requirements.lock.txt /app/requirements.lock.txt
RUN pip install --no-cache-dir -r requirements.lock.txt
COPY Ai-System/main.py Ai-System/schemas.py Ai-System/safe_errors.py /app/
COPY Ai-System/services /app/services/
COPY Ai-System/models /app/models/
COPY clinical_core /clinical_core/
RUN useradd --uid 10001 --create-home ehr
USER 10001
EXPOSE 5001
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5001/health',timeout=3)"
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "5001", "--no-access-log"]
