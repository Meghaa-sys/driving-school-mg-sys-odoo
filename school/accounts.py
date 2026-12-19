from django.db import IntegrityError, connection, transaction
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import AuthenticatedWithoutProfile, IsAdmin
from .models import Instructor, Learner, Profile
from .responses import EnvelopeMixin

RECORDS = {'instructor': Instructor, 'learner': Learner}


def confirmed_user(email):
    if connection.vendor != 'postgresql':
        raise ValidationError('Account linking requires Supabase.')
    with connection.cursor() as cursor:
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
                if confirmed_user(email) != user.pk:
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

    def post(self, request, role, pk):
        try:
            with transaction.atomic():
                record = get_object_or_404(RECORDS[role].objects.select_for_update(), pk=pk)
                if not record.is_active or record.user_id or not record.email.strip():
                    raise ValidationError('Choose an active, unlinked record with an email address.')
                if not isinstance(request.data, dict) or request.data.get('email') != record.email:
                    raise ValidationError('The email has changed. Refresh before linking.')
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
        Profile.objects.filter(pk=record.user_id, role=role).delete()
        record.user_id = None
        record.self_link_blocked = True
        record.save(update_fields=['user_id', 'self_link_blocked'])
        return Response({'linked': False})
