import uuid
import jwt
from django.conf import settings
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import BasePermission
from .models import Profile

class SupabaseAuthentication(BaseAuthentication):
    def authenticate_header(self, request): return 'Bearer'
    def authenticate(self, request):
        if settings.DEV_AUTH_BYPASS:
            from types import SimpleNamespace
            from .models import Instructor, Learner
            role = request.path.strip('/').split('/')[1:2]
            role = role[0] if role else ''
            if role in ('admin', 'instructor', 'learner'):
                model = {'instructor': Instructor, 'learner': Learner}.get(role)
                record = model.objects.filter(is_active=True).order_by('created_at').first() if model else None
                return (SimpleNamespace(is_authenticated=True, role=role, pk=None, dev_record=record), None)
        parts = get_authorization_header(request).split()
        if not parts: return None
        if len(parts) != 2 or parts[0].lower() != b'bearer': raise AuthenticationFailed('Invalid Authorization header.')
        try:
            token = parts[1].decode('ascii')
            algorithm = settings.SUPABASE_JWT_ALGORITHM
            if not settings.SUPABASE_URL or algorithm not in ('HS256', 'RS256', 'ES256'): raise ValueError('Authentication is not configured')
            if algorithm == 'HS256':
                key = settings.SUPABASE_JWT_SECRET
                if not key: raise ValueError('JWT secret is not configured')
            else:
                key = jwt.PyJWKClient(settings.SUPABASE_URL + '/auth/v1/.well-known/jwks.json', timeout=5).get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=[algorithm], issuer=settings.SUPABASE_URL + '/auth/v1', audience='authenticated', options={'require': ['exp','iss','sub','aud']})
            user_id = uuid.UUID(claims['sub'])
        except (jwt.PyJWTError, ValueError, TypeError, UnicodeError, OSError):
            raise AuthenticationFailed('Invalid or expired access token.')
        profile = Profile.objects.filter(pk=user_id).first()
        return (profile if profile else AuthenticatedWithoutProfile(), token)

class AuthenticatedWithoutProfile:
    is_authenticated = True

class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and getattr(request.user, 'role', None) == 'admin')
