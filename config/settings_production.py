from urllib.parse import urlsplit
from decouple import config, Csv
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
if not all(config(name, default='') for name in ('DB_HOST', 'DB_USER', 'DB_NAME', 'DB_PASSWORD')):
    raise ImproperlyConfigured('Set DB_HOST, DB_USER, DB_NAME and DB_PASSWORD for production.')
if not config('ALLOWED_HOSTS', default='').strip() or not ALLOWED_HOSTS or any(
        not host or '*' in host or host.startswith('.') or '/' in host for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured('Set explicit ALLOWED_HOSTS for production.')
if not SUPABASE_URL or urlsplit(SUPABASE_URL).path or not urlsplit(SUPABASE_URL).hostname:  # noqa: F405
    raise ImproperlyConfigured('Set SUPABASE_URL for production.')
if not SUPABASE_URL.startswith('https://') or SUPABASE_JWT_ALGORITHM not in ('ES256', 'RS256', 'HS256'):  # noqa: F405
    raise ImproperlyConfigured('Set an HTTPS Supabase URL and a supported JWT algorithm.')
if SUPABASE_JWT_ALGORITHM == 'HS256' and len(SUPABASE_JWT_SECRET) < 32:  # noqa: F405
    raise ImproperlyConfigured('Set a SUPABASE_JWT_SECRET of at least 32 characters for HS256.')

if DATABASES['default']['OPTIONS']['sslmode'] not in ('require', 'verify-ca', 'verify-full'):
    raise ImproperlyConfigured('Require TLS for the Supabase connection.')
if config('VITE_SUPABASE_URL', default=SUPABASE_URL).rstrip('/') != SUPABASE_URL:
    raise ImproperlyConfigured('Frontend and backend must use the same Supabase URL.')

# Only a trusted TLS terminator may forward requests to the application.
MIDDLEWARE += ['django.middleware.csrf.CsrfViewMiddleware', 'django.middleware.clickjacking.XFrameOptionsMiddleware']  # noqa: F405
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = config('HSTS_INCLUDE_SUBDOMAINS', default=False, cast=bool)
SECURE_HSTS_PRELOAD = config('HSTS_PRELOAD', default=False, cast=bool)
if SECURE_HSTS_PRELOAD and not SECURE_HSTS_INCLUDE_SUBDOMAINS:
    raise ImproperlyConfigured('HSTS preload needs subdomain coverage.')
USE_PRIVATE_AUTH_FUNCTIONS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
CORS_ALLOWED_ORIGINS = config('CORS_ALLOWED_ORIGINS', default='', cast=Csv())
CSRF_TRUSTED_ORIGINS = config('CSRF_TRUSTED_ORIGINS', default='', cast=Csv())
for origin in CORS_ALLOWED_ORIGINS + CSRF_TRUSTED_ORIGINS:
    parsed = urlsplit(origin)
    if (not parsed.hostname or parsed.username or '*' in origin
            or origin != 'https://' + parsed.netloc):
        raise ImproperlyConfigured('Use exact HTTPS origins without paths or trailing slashes.')
SECURE_REFERRER_POLICY = 'no-referrer'
SECURE_CROSS_ORIGIN_OPENER_POLICY = 'same-origin'
CSRF_COOKIE_HTTPONLY = True
# The API is JSON only. Keep callback arguments, credentials and SQL out of logs.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {'safe': {'format': '{levelname} {name} {message}', 'style': '{'}},
    'handlers': {'console': {'class': 'logging.StreamHandler', 'formatter': 'safe'}},
    'loggers': {
        'firstgear': {'handlers': ['console'], 'level': 'INFO', 'propagate': False},
        'django.request': {'handlers': [], 'level': 'CRITICAL', 'propagate': False},
        'django.security': {'handlers': [], 'level': 'CRITICAL', 'propagate': False},
    },
}
