FROM python:3.11-slim
WORKDIR /app
ENV HF_HOME=/app/data/hf OMP_NUM_THREADS=2 TOKENIZERS_PARALLELISM=false
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 ca-certificates && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.5.1 && pip install --no-cache-dir -r requirements.txt gunicorn
COPY config.yaml .
COPY src/ src/
COPY notes/recommendation-data/listings.csv.gz notes/recommendation-data/reviews.csv.gz notes/recommendation-data/
RUN python -m src.local --download && python -m src.catalog && python -m src.reviews --download
ENV HF_HUB_OFFLINE=1 PORT=8765
EXPOSE 8765
CMD ["sh","-c","exec gunicorn --bind 0.0.0.0:$PORT --workers 1 --timeout 180 'src.serve:create_app()'"]
