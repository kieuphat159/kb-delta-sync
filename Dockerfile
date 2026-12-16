FROM python:3.14-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 TIKTOKEN_CACHE_DIR=/opt/tiktoken

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -c "import tiktoken; tiktoken.get_encoding('cl100k_base')"

COPY main.py .
COPY kbsync kbsync

RUN useradd --create-home --uid 1000 app && mkdir data && chown app data
USER app

CMD ["python", "main.py"]
