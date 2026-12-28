FROM python:3.14-slim AS builder
WORKDIR /app
RUN python -m venv /venv
COPY requirements.txt .
RUN /venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.14-slim
RUN useradd --system --uid 10001 --no-create-home appuser
WORKDIR /app
COPY --from=builder /venv /venv
COPY ./app ./app
USER appuser
ENV PATH="/venv/bin:$PATH"
EXPOSE 8000
CMD ["fastapi", "run", "app/main.py", "--host", "0.0.0.0", "--port", "8000"]