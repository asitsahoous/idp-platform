FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 UV_LINK_MODE=copy
RUN pip install --no-cache-dir uv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev
ENV PATH="/app/.venv/bin:$PATH"
RUN useradd --create-home --uid 10001 idp && mkdir -p /data/artifacts && chown -R idp /data
USER idp
EXPOSE 8000
CMD ["idp", "serve", "--host", "0.0.0.0", "--port", "8000"]
