from decouple import config
from django.core.exceptions import ImproperlyConfigured
from .settings import *  # noqa: F403

# Fail closed when a deployment is missing its private configuration.
if config('DEV_AUTH_BYPASS', default=False, cast=bool):
    raise ImproperlyConfigured('Development authentication bypass must be disabled in production.')
if SECRET_KEY.startswith(('development-only-', 'replace-with-')) or len(SECRET_KEY) < 50:  # noqa: F405
    raise ImproperlyConfigured('Set a strong DJANGO_SECRET_KEY for production.')
if DEBUG:  # noqa: F405
    raise ImproperlyConfigured('DEBUG must be False in production.')
if config('USE_SQLITE', default=False, cast=bool):
    raise ImproperlyConfigured('Production requires PostgreSQL for booking locks.')
if not config('DB_HOST', default='') or not config('DB_PASSWORD', default=''):
    raise ImproperlyConfigured('Set DB_HOST and DB_PASSWORD for production.')
if not config('ALLOWED_HOSTS', default='') or '*' in ALLOWED_HOSTS:  # noqa: F405
    raise ImproperlyConfigured('Set explicit ALLOWED_HOSTS for production.')
if not SUPABASE_URL:  # noqa: F405
    raise ImproperlyConfigured('Set SUPABASE_URL for production.')
if not SUPABASE_URL.startswith('https://') or SUPABASE_JWT_ALGORITHM not in ('ES256', 'RS256', 'HS256'):  # noqa: F405
    raise ImproperlyConfigured('Set an HTTPS Supabase URL and a supported JWT algorithm.')
if SUPABASE_JWT_ALGORITHM == 'HS256' and len(SUPABASE_JWT_SECRET) < 32:  # noqa: F405
    raise ImproperlyConfigured('Set a SUPABASE_JWT_SECRET of at least 32 characters for HS256.')

if DATABASES['default']['OPTIONS']['sslmode'] not in ('require', 'verify-ca', 'verify-full'):
    raise ImproperlyConfigured('Require TLS for the Supabase connection.')
if config('VITE_SUPABASE_URL', default=SUPABASE_URL).rstrip('/') != SUPABASE_URL:
    raise ImproperlyConfigured('Frontend and backend must use the same Supabase URL.')

# The application server is private to the supplied reverse proxy.
MIDDLEWARE += ['django.middleware.csrf.CsrfViewMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware']  # noqa: F405
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
CORS_ALLOWED_ORIGINS = []
