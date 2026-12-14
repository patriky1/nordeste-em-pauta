#!/bin/sh
# Inicia a API no Render (ver render.yaml). Um processo com threads cabe nos 512 MB gratuitos.
set -e
python manage.py migrate --noinput
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers 1 --threads 4 --timeout 120
