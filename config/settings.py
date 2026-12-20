from pathlib import Path
from decouple import config, Csv
from corsheaders.defaults import default_headers
BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = config('DJANGO_SECRET_KEY', default='development-only-change-me')
DEBUG = config('DEBUG', default=False, cast=bool)
ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='localhost,127.0.0.1', cast=Csv())
INSTALLED_APPS = ['django.contrib.contenttypes', 'rest_framework', 'corsheaders', 'school']
MIDDLEWARE = ['corsheaders.middleware.CorsMiddleware', 'django.middleware.common.CommonMiddleware', 'django.middleware.security.SecurityMiddleware']
ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
USE_TZ = True
TIME_ZONE = config('TIME_ZONE', default='Asia/Kolkata')
if config('USE_SQLITE', default=False, cast=bool):
    DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}
else:
    DATABASES = {'default': {'ENGINE': 'django.db.backends.postgresql', 'NAME': config('DB_NAME', default='postgres'), 'USER': config('DB_USER', default='postgres'), 'PASSWORD': config('DB_PASSWORD', default=''), 'HOST': config('DB_HOST', default='localhost'), 'PORT': config('DB_PORT', default='5432'), 'OPTIONS': {'sslmode': config('DB_SSLMODE', default='require')}, 'CONN_MAX_AGE': 0}}
if not config('USE_SQLITE', default=False, cast=bool):
    DATABASES['default']['OPTIONS']['connect_timeout'] = 6
CORS_ALLOW_HEADERS = (*default_headers, 'idempotency-key')
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
CORS_ALLOWED_ORIGINS = config('CORS_ALLOWED_ORIGINS', default='http://localhost:3000,http://127.0.0.1:3000', cast=Csv())
SUPABASE_URL = config('SUPABASE_URL', default='').rstrip('/')
SUPABASE_JWT_ALGORITHM = config('SUPABASE_JWT_ALGORITHM', default='ES256')
SUPABASE_JWT_SECRET = config('SUPABASE_JWT_SECRET', default='')
REST_FRAMEWORK = {'DEFAULT_AUTHENTICATION_CLASSES': ['school.authentication.SupabaseAuthentication'], 'DEFAULT_PERMISSION_CLASSES': ['school.authentication.IsAdmin'], 'UNAUTHENTICATED_USER': None, 'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination', 'PAGE_SIZE': 20, 'EXCEPTION_HANDLER': 'school.responses.exception_handler'}
REST_FRAMEWORK['DEFAULT_RENDERER_CLASSES'] = ['rest_framework.renderers.JSONRenderer']
REST_FRAMEWORK['DEFAULT_AUTHENTICATION_CLASSES'].insert(0, 'school.authentication.SchoolAuthentication')
