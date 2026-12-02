"""ASGI config for the Kanto Kopi Web System."""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kanto_kopi_websys.settings')

application = get_asgi_application()
