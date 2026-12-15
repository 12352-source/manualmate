FROM python:3.13-slim

# Layout mirrors the repo: config.py finds ../frontend and the *.md docs relative to backend/.
WORKDIR /srv
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/app backend/app
COPY frontend frontend
COPY README.md PROTOTYPE.md STATUS.md ./

# State is ephemeral on Cloud Run (resets when idle). Uploaded manuals live under /tmp.
ENV MANUALMATE_DATA=/tmp/manualmate-data
RUN useradd --no-create-home --uid 10001 app
USER app

WORKDIR /srv/backend
EXPOSE 8080
# 0.0.0.0 is the sanctioned container exception: ingress + IAP are the boundary here.
# The local `just demo` entrypoint stays bound to 127.0.0.1.
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
