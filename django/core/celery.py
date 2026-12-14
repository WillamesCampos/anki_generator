"""
Celery app: RabbitMQ (broker) + Redis (result backend).

Tasks are autodiscovered from installed apps. Asynchronous work for AI,
WhatsApp and reports is added in the corresponding roadmap milestones.
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings.local")

app = Celery("anki_generator")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
