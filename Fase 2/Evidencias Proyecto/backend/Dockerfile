# ============================================
# STAGE 1: Build dependencies
# ============================================
FROM python:3.12-slim AS builder

WORKDIR /app

# Install system dependencies needed for PostgreSQL
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ============================================
# STAGE 2: Production image
# ============================================
FROM python:3.12-slim

WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages from builder stage
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application source code
COPY ./app ./app

# Expose port
EXPOSE 8000

# Puerto en el que escucha el proceso. Render (y otros PaaS) inyectan `PORT`;
# 8000 es el default local y el que documenta EXPOSE.
ENV PORT=8000

# Health check: consulta el mismo puerto que el arranque (${PORT} se expande en
# tiempo de ejecucion, no en el build).
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD sh -c 'curl -fsS "http://127.0.0.1:${PORT}/health" || exit 1'

# Run the application
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --no-access-log"]
