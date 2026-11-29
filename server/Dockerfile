
# syntax=docker/dockerfile:1.7

FROM python:3.12-slim

WORKDIR /app

# Install Python dependencies using temporary NetFree certificates
COPY requirements.txt .

RUN --mount=type=secret,id=netfree_ca,target=/run/secrets/netfree-ca.crt \
    pip install --no-cache-dir \
    --cert /run/secrets/netfree-ca.crt \
    -r requirements.txt

# Copy application source files only
COPY app/ ./app/
COPY __init__.py .

# Start FastAPI
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
