FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 BCL_DB_PATH=/var/lib/bcl/library.sqlite3
RUN groupadd --gid 10001 bcl && useradd --uid 10001 --gid bcl --no-create-home --shell /usr/sbin/nologin bcl \
    && install -o bcl -g bcl -m 700 -d /var/lib/bcl /srv/bcl-archive
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py ./app.py
COPY archivist.py ./archivist.py
COPY reading_room.py ./reading_room.py
COPY deploy/fetch_archive.py deploy/hosted-archive-manifest.json deploy/approved-ids.json deploy/unpack_vendor_assets.py ./deploy/
COPY deploy/vendor-assets ./deploy/vendor-assets/
COPY public ./public
RUN python deploy/unpack_vendor_assets.py
USER bcl
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).read()"]
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
