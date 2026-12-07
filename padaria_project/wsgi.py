"""Ponto de entrada WSGI (servidores de produção como gunicorn)."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "padaria_project.settings")
application = get_wsgi_application()
