FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY app.py /app/app.py
COPY build_model.py /app/build_model.py
COPY index.html /app/index.html

RUN useradd -m -u 1001 ctf && chown -R ctf:ctf /app
USER ctf

EXPOSE 5000

CMD ["python", "/app/app.py"]
