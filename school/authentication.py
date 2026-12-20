import hashlib
import uuid
from functools import lru_cache
from django.db import connection
import jwt
from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import BasePermission
from .models import Profile, SchoolLogin


def session_digest(token):
    return hashlib.sha256(token).hexdigest()


class SchoolAuthentication(BaseAuthentication):
    def authenticate_header(self, request):
        return 'Bearer'

    def authenticate(self, request):
        parts = get_authorization_header(request).split()
        if len(parts) != 2 or parts[0].lower() != b'bearer' or not parts[1].startswith(b'fg_'):
            return None
        login = SchoolLogin.objects.select_related('profile').filter(
            session_digest=session_digest(parts[1]), expires_at__gt=timezone.now(),
            profile__role__in=['instructor', 'learner'],
        ).first()
        if not login:
            raise AuthenticationFailed('Session expired. Sign in again.')
        return login.profile, login

@lru_cache(maxsize=4)
def signing_keys(url):
    return jwt.PyJWKClient(url + '/auth/v1/.well-known/jwks.json', timeout=5, lifespan=300)


def active_session(user_id, session_id):
    with connection.cursor() as cursor:
        if getattr(settings, 'USE_PRIVATE_AUTH_FUNCTIONS', False):
            cursor.execute('SELECT firstgear_private.active_session(%s, %s)', [user_id, session_id])
            return cursor.fetchone()[0]
        cursor.execute("""
            SELECT 1 FROM auth.sessions s JOIN auth.users u ON u.id = s.user_id
            WHERE s.id = %s AND s.user_id = %s
              AND (s.not_after IS NULL OR s.not_after > now())
              AND u.deleted_at IS NULL AND NOT u.is_anonymous
              AND u.email_confirmed_at IS NOT NULL
              AND (u.banned_until IS NULL OR u.banned_until <= now())
        """, [session_id, user_id])
        return cursor.fetchone() is not None


class SupabaseAuthentication(BaseAuthentication):
    def authenticate_header(self, request): return 'Bearer'
    def authenticate(self, request):
        parts = get_authorization_header(request).split()
        if not parts: return None
        if len(parts) != 2 or len(parts[1]) > 16384 or parts[0].lower() != b'bearer': raise AuthenticationFailed('Invalid Authorization header.')
        try:
            token = parts[1].decode('ascii')
            algorithm = settings.SUPABASE_JWT_ALGORITHM
            if not settings.SUPABASE_URL or algorithm not in ('HS256', 'RS256', 'ES256'): raise ValueError('Authentication is not configured')
            if algorithm == 'HS256':
                key = settings.SUPABASE_JWT_SECRET
                if not key: raise ValueError('JWT secret is not configured')
            else:
                key = signing_keys(settings.SUPABASE_URL).get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=[algorithm], issuer=settings.SUPABASE_URL + '/auth/v1', audience='authenticated', options={'require': ['exp','iss','sub','aud']})
            if claims.get('is_anonymous', False) or not isinstance(claims['sub'], str):
                raise AuthenticationFailed('Invalid access token.')
            user_id = uuid.UUID(claims['sub'])
            if connection.vendor == 'postgresql':
                session_id = uuid.UUID(str(claims.get('session_id')))
                if not active_session(user_id, session_id):
                    raise AuthenticationFailed('Session is no longer active.')
        except (jwt.PyJWTError, OverflowError, ValueError, TypeError, AttributeError, UnicodeError, OSError):
            raise AuthenticationFailed('Invalid or expired access token.')
        profile = Profile.objects.filter(pk=user_id).first()
        return (profile if profile else AuthenticatedWithoutProfile(user_id, claims.get('email')), token)

class AuthenticatedWithoutProfile:
    is_authenticated = True

    def __init__(self, user_id, email):
        self.pk = user_id
        self.email = email

class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and getattr(request.user, 'role', None) == 'admin')
