# Flask application image for the Campus Notice Board laboratory.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Run the application as an unprivileged user.
RUN groupadd --system app && useradd --system --gid app --no-create-home app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# The application directory contains app.py, templates/ and static/.
COPY --chown=app:app app/ ./

USER app
EXPOSE 5000

# Basic container-level health check (Docker Compose defines the same check).
HEALTHCHECK --interval=5s --timeout=3s --start-period=3s --retries=5 \
  CMD python -c "import sys, urllib.request; r = urllib.request.urlopen('http://127.0.0.1:5000/healthz', timeout=2); sys.exit(0 if r.status == 200 else 1)"

# Gunicorn serves the Flask application and logs every request to stdout.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--threads", "2", \
     "--timeout", "30", "--graceful-timeout", "10", \
     "--access-logfile", "-", "--error-logfile", "-", "app:app"]
