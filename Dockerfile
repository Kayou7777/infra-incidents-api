FROM python:3.14-slim AS builder
WORKDIR /app
RUN python -m venv /venv
COPY requirements.txt .
RUN /venv/bin/pip install --no-cache-dir -r requirements.txt \
    && rm -rf /venv/lib/python3.14/site-packages/pip* \
              /venv/lib/python3.14/site-packages/setuptools* \
              /venv/bin/pip*

FROM python:3.14-slim
RUN rm -rf /usr/local/lib/python3.14/site-packages/pip* \
           /usr/local/lib/python3.14/site-packages/setuptools* \
           /usr/local/lib/python3.14/site-packages/pkg_resources \
           /usr/local/lib/python3.14/ensurepip \
           /usr/local/bin/pip* \
    && useradd --system --uid 10001 --no-create-home appuser
WORKDIR /app
COPY --from=builder /venv /venv
COPY ./app ./app
COPY ./monitor ./monitor
USER appuser
ENV PATH="/venv/bin:$PATH"
EXPOSE 8000
CMD ["fastapi", "run", "app/main.py", "--host", "0.0.0.0", "--port", "8000"]
