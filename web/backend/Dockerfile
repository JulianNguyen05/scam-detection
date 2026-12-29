# Build từ thư mục gốc của dự án: cần src/ và uv.lock
FROM python:3.11-slim
RUN pip install --no-cache-dir uv
WORKDIR /app
ENV UV_LINK_MODE=copy PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --extra web --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev --extra web --no-editable
COPY web/backend/app ./app

RUN useradd --no-create-home app
USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s \
    CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/health', timeout=2)"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
