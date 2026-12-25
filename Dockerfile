FROM python:3.14-slim-trixie
RUN pip install --no-cache-dir "psycopg[binary]==3.3.10"
USER 1000:1000
