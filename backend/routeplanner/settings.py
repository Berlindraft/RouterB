import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "django-insecure-routerb-local-only" if DEBUG else "")
if not SECRET_KEY:
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY when DJANGO_DEBUG=0.")

ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
ROOT_URLCONF = "routeplanner.urls"
INSTALLED_APPS = ["routeplanner"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "django.middleware.common.CommonMiddleware"]
USE_TZ = True
DATA_UPLOAD_MAX_MEMORY_SIZE = 4096
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "OPTIONS": {"MAX_ENTRIES": 64},
    },
}

FUEL_CSV = Path(os.getenv("ROUTER_FUEL_CSV", BASE_DIR / "data/fuel-prices-for-be-assessment.csv"))
PLACE_CSV = BASE_DIR / "data/us-places.csv.gz"
STATION_COORDINATES_CSV = BASE_DIR / "data/station-coordinates.csv"
OSRM_URL = os.getenv("ROUTER_OSRM_URL", "https://routing.openstreetmap.de/routed-car").rstrip("/")
