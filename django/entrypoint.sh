#!/bin/sh
set -e

if [ "$1" = "web" ]; then
    python manage.py migrate --noinput
    exec python manage.py runserver 0.0.0.0:8000
elif [ "$1" = "celery-worker" ]; then
    exec celery -A core worker --loglevel=info
elif [ "$1" = "celery-beat" ]; then
    # `--schedule` lives outside /app on purpose: /app is a host bind mount in
    # dev, which overrides the image's chown, so the non-root anki_generator
    # user could not write the scheduler state file there.
    exec celery -A core beat --loglevel=info --schedule=/var/lib/celery/celerybeat-schedule
else
    exec "$@"
fi
