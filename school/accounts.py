import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.throttling import AnonRateThrottle
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import AuthenticatedWithoutProfile, IsAdmin, SchoolAuthentication, session_digest
from .models import Instructor, Learner, Profile, SchoolLogin
from .responses import EnvelopeMixin

RECORDS = {'instructor': Instructor, 'learner': Learner}


class LoginThrottle(AnonRateThrottle):
    rate = '10/min'
    scope = 'school_login'


class RegistrationSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=list(RECORDS))
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(min_length=12, max_length=256, trim_whitespace=False, write_only=True)

    def validate_password(self, value):
        if not value.strip():
            raise serializers.ValidationError('Choose a password containing more than spaces.')
        return value


def school_account(login):
    profile = login.profile
    record = RECORDS[profile.role].objects.filter(user_id=profile.pk).first()
    if record is None:
        # A registration proves ownership of a password, not of any pre-existing school data.
        return {'name': profile.name, 'role': profile.role, 'email': login.email,
                'linked': False, 'account_code': profile.pk.hex[:12].upper()}
    if not record.is_active or record.email.strip().lower() != login.email:
        raise PermissionDenied('This school record is inactive or has changed. Contact the school.')
    return {'name': record.name, 'role': profile.role, 'linked': True}


def start_session(login, status=200):
    account = school_account(login)
    token = 'fg_' + secrets.token_urlsafe(32)
    if not SchoolLogin.objects.filter(pk=login.pk, password_hash=login.password_hash).update(
        session_digest=session_digest(token.encode()), expires_at=timezone.now() + timedelta(hours=8)
    ):
        raise ValidationError('Account changed. Sign in again.')
    return Response({**account, 'access_token': token}, status=status)


class Register(EnvelopeMixin, APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [LoginThrottle]

    @transaction.atomic
    def post(self, request):
        form = RegistrationSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        email = data['email'].lower()
        if Profile.objects.filter(email__iexact=email).exists():
            raise ValidationError('An account already uses this email. Sign in instead.')
        profile = Profile.objects.create(id=uuid.uuid4(), name=data['name'], email=email, role=data['role'])
        login = SchoolLogin.objects.create(profile=profile, email=email,
                                           password_hash=make_password(data['password']))
        return start_session(login, status=201)


class DirectSignIn(EnvelopeMixin, APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [LoginThrottle]

    def post(self, request):
        role = serializers.ChoiceField(choices=list(RECORDS)).run_validation(request.data.get('role'))
        email = serializers.EmailField(max_length=254).run_validation(request.data.get('email')).lower()
        password = serializers.CharField(trim_whitespace=False, max_length=256).run_validation(request.data.get('password'))
        denied = 'Check your role, email and password.'
        login = SchoolLogin.objects.select_related('profile').filter(email=email, profile__role=role).first()
        if not login:
            make_password(password)  # Keep missing accounts on the same password hashing path.
            raise ValidationError(denied)
        if not check_password(password, login.password_hash):
            raise ValidationError(denied)
        return start_session(login)


class DirectSignOut(EnvelopeMixin, APIView):
    authentication_classes = [SchoolAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        SchoolLogin.objects.filter(pk=request.user.pk, session_digest=request.auth.session_digest).update(
            session_digest=None, expires_at=None)
        return Response({'signed_out': True})


def confirmed_user(email):
    if connection.vendor != 'postgresql':
        raise ValidationError('Account linking requires Supabase.')
    with connection.cursor() as cursor:
        if getattr(settings, 'USE_PRIVATE_AUTH_FUNCTIONS', False):
            cursor.execute('SELECT * FROM firstgear_private.confirmed_user(%s)', [email])
        else:
            cursor.execute("""
            SELECT id FROM auth.users
            WHERE lower(email) = lower(%s) AND email_confirmed_at IS NOT NULL
              AND deleted_at IS NULL AND NOT is_anonymous
              AND (banned_until IS NULL OR banned_until <= now())
            LIMIT 2
        """, [email])
        rows = cursor.fetchall()
    if len(rows) != 1:
        raise ValidationError('No unique confirmed account found. Check the email and ask the user to verify it.')
    return rows[0][0]


def link_record(record, role, user_id):
    # Both callers hold a row lock and have checked the current confirmed email.
    if Profile.objects.filter(pk=user_id).exists() or any(
        model.objects.filter(user_id=user_id).exists() for model in RECORDS.values()
    ):
        raise ValidationError('That account is already assigned.')
    Profile.objects.create(id=user_id, role=role, name=record.name, email=record.email)
    record.user_id = user_id
    record.save(update_fields=['user_id'])


class CurrentAccount(EnvelopeMixin, APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if isinstance(request.auth, SchoolLogin):
            return Response(school_account(request.auth))
        user = request.user
        role = getattr(user, 'role', None)
        if role == 'admin':
            name = user.name
        elif role in RECORDS:
            name = RECORDS[role].objects.filter(user_id=user.pk, is_active=True).values_list('name', flat=True).first()
        else:
            name = None
        if not name:
            raise PermissionDenied('Ask your administrator to link or activate your account.')
        return Response({'role': role, 'name': name})

    def post(self, request):
        """Finish first sign-in using only the session identity and a school-approved role."""
        role = request.data.get('role') if isinstance(request.data, dict) else None
        if not isinstance(role, str) or role not in RECORDS:
            raise ValidationError({'role': 'Choose instructor or learner.'})
        user = request.user
        if not isinstance(user, AuthenticatedWithoutProfile):
            if user.role != role:
                raise PermissionDenied('This account belongs to a different role.')
            return self.get(request)

        denied = 'Check your role and school email or contact the school for access.'
        if not isinstance(user.email, str) or not user.email.strip():
            raise PermissionDenied(denied)
        email = user.email.strip()
        try:
            with transaction.atomic():
                # A token can outlive an email change. Check the current Supabase owner.
                if confirmed_user(email) != user.pk or set(request.data) != {'role'}:
                    raise PermissionDenied(denied)
                matches = list(RECORDS[role].objects.select_for_update().filter(
                    email__iexact=email
                ).order_by('pk')[:2])
                if len(matches) != 1:
                    raise PermissionDenied(denied)
                record = matches[0]
                if not record.is_active or record.self_link_blocked or record.user_id:
                    raise PermissionDenied(denied)
                link_record(record, role, user.pk)
        except (IntegrityError, ValidationError):
            raise PermissionDenied(denied)
        return Response({'role': role, 'name': record.name})


class AccountLink(EnvelopeMixin, APIView):
    permission_classes = [IsAdmin]

    @transaction.atomic
    def patch(self, request, role, pk):
        record = get_object_or_404(RECORDS[role].objects.select_for_update(), pk=pk)
        email = serializers.EmailField(max_length=254).run_validation(request.data.get('email')).lower()
        password = serializers.CharField(min_length=12, max_length=256, trim_whitespace=False).run_validation(
            request.data.get('password'))
        if not password.strip() or not record.is_active or email != record.email.strip().lower():
            raise ValidationError('Check the password and the active school record.')
        if request.data.get('user_id') != (str(record.user_id) if record.user_id else None):
            raise ValidationError('Account changed. Refresh before setting a password.')
        if Profile.objects.filter(email__iexact=email).exclude(pk=record.user_id).exists():
            raise ValidationError('That email is already assigned to another account.')
        if record.user_id:
            login = get_object_or_404(SchoolLogin.objects.select_for_update(of=('self',)),
                                      profile_id=record.user_id, profile__role=role, email=email)
        else:
            link_record(record, role, uuid.uuid4())
            login = SchoolLogin(profile_id=record.user_id, email=email)
        login.password_hash = make_password(password)
        login.session_digest = None
        login.expires_at = None
        login.save()
        return Response({'linked': True})

    def post(self, request, role, pk):
        try:
            with transaction.atomic():
                record = get_object_or_404(RECORDS[role].objects.select_for_update(), pk=pk)
                if not record.is_active or record.user_id or not record.email.strip():
                    raise ValidationError('Choose an active, unlinked record with an email address.')
                if not isinstance(request.data, dict) or request.data.get('email') != record.email:
                    raise ValidationError('The email has changed. Refresh before linking.')
                if 'account_code' in request.data:
                    code = serializers.RegexField(r'^[0-9a-fA-F]{12}$').run_validation(request.data['account_code'])
                    login = SchoolLogin.objects.select_for_update(of=('self',)).filter(
                        email=record.email.strip().lower(), profile__role=role).first()
                    if (not login or not secrets.compare_digest(login.pk.hex[:12], code.lower())
                            or RECORDS[role].objects.filter(user_id=login.pk).exists()):
                        raise ValidationError('Check the account code, email and role.')
                    record.user_id = login.pk
                    record.save(update_fields=['user_id'])
                else:
                    user_id = confirmed_user(record.email.strip())
                    link_record(record, role, user_id)
        except IntegrityError:
            raise ValidationError('Account could not be linked. Refresh and check its assignment.')
        return Response({'linked': True})

    @transaction.atomic
    def delete(self, request, role, pk):
        record = get_object_or_404(RECORDS[role].objects.select_for_update(), pk=pk)
        if not record.user_id or str(record.user_id) != request.query_params.get('user'):
            raise ValidationError('Account has changed. Refresh before unlinking.')
        # Unlinking an enrolment revokes its access but keeps the person's registration.
        direct = SchoolLogin.objects.filter(profile_id=record.user_id).update(
            session_digest=None, expires_at=None)
        if not direct:
            Profile.objects.filter(pk=record.user_id, role=role).delete()
        record.user_id = None
        record.self_link_blocked = True
        record.save(update_fields=['user_id', 'self_link_blocked'])
        return Response({'linked': False})
