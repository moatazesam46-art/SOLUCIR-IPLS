FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m -u 1000 user && chown -R user /app
USER user
ENV PORT=7860 HOST=0.0.0.0
EXPOSE 7860
# PORT is set by the host (Hugging Face uses 7860, Render sets its own)
CMD gunicorn app_solucir:server --bind 0.0.0.0:${PORT} --workers 1 --threads 4 --timeout 120
