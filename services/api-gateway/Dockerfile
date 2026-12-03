FROM python:3.11-slim
WORKDIR /app
COPY services/api-gateway/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --timeout 120 --index-url https://download.pytorch.org/whl/cpu torch \
    && pip install --no-cache-dir --timeout 120 -r requirements.txt
COPY shared /app/shared
COPY services/api-gateway /app/services/api_gateway
COPY services/rag-engine /app/services/rag_engine
ENV PYTHONPATH=/app
EXPOSE 8000
CMD ["uvicorn", "services.api_gateway.main:app", "--host", "0.0.0.0", "--port", "8000"]
