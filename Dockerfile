# Dockerfile for Hugging Face Spaces (Docker SDK)
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# System deps (add more if you have native builds)
RUN apt-get update && apt-get install -y --no-install-recommends \
      curl \
      build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install Poetry
RUN curl -sSL https://install.python-poetry.org | python3 -
ENV PATH="/root/.local/bin:$PATH"

WORKDIR /app

# Install Python deps via Poetry (no virtualenv inside container)
COPY pyproject.toml poetry.lock* /app/
RUN poetry config virtualenvs.create false \
 && poetry install --no-dev --no-interaction --no-ansi

# Copy the app code
COPY . /app

# Streamlit config
ENV STREAMLIT_SERVER_HEADLESS=true

# Spaces sets $PORT at runtime. Expose a sensible default for local runs.
EXPOSE 7860

# Run Streamlit on the HF-provided port, bind to all interfaces
CMD ["bash","-lc","streamlit run app/Home.py --server.address 0.0.0.0 --server.port ${PORT:-7860}"]
