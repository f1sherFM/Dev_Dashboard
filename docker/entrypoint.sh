#!/bin/sh
set -e

python - <<'PY'
import os
import time

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
from django.db import connection
from django.db.utils import OperationalError

from config.container import server_port

server_port()  # Reject invalid configuration before applying any migrations.
django.setup()

max_attempts = int(os.getenv("DB_WAIT_ATTEMPTS", "30"))
delay_seconds = float(os.getenv("DB_WAIT_DELAY", "1"))

for attempt in range(1, max_attempts + 1):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        break
    except OperationalError:
        if attempt == max_attempts:
            raise
        time.sleep(delay_seconds)
PY

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec "$@"
