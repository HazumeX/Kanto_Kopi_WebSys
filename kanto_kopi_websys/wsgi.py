"""WSGI config for the Kanto Kopi Web System."""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kanto_kopi_websys.settings')

application = get_wsgi_application()
