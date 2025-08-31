FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
      curl build-essential \
    && rm -rf /var/lib/apt/lists/*

# Pin Poetry to 1.8.3 (keeps --no-dev)
RUN pip install --upgrade pip "poetry==1.8.3"

WORKDIR /app

COPY pyproject.toml poetry.lock* /app/
RUN poetry config virtualenvs.create false \
 && poetry install --no-dev --no-interaction --no-ansi

COPY . /app

ENV STREAMLIT_SERVER_HEADLESS=true
EXPOSE 7860
CMD ["bash","-lc","streamlit run app/Home.py --server.address 0.0.0.0 --server.port ${PORT:-7860}"]
