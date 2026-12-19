import uuid
from datetime import timedelta
from unittest.mock import patch

import jwt
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.exceptions import ValidationError

from .models import Course, Instructor, Learner, Profile


SECRET = 'unit-test-only-supabase-secret-for-account-tests'
ISSUER = 'https://test.supabase.co'


@override_settings(SUPABASE_URL=ISSUER, SUPABASE_JWT_ALGORITHM='HS256', SUPABASE_JWT_SECRET=SECRET)
class AccountTests(TestCase):
    def setUp(self):
        self.admin = Profile.objects.create(id=uuid.uuid4(), name='Manager', email='admin@example.com', role='admin')
        self.manager = self.as_user(self.admin.id)
        self.teacher = Instructor.objects.create(name='Teacher', email='teacher@example.com', phone='123')
        self.student = Learner.objects.create(name='Student', email='student@example.com', phone='456',
            address='Street', joined_date=timezone.localdate(),
            course=Course.objects.create(name='Car', fee=500, duration=30, total_lessons=5))

    def as_user(self, uid, **extra):
        client = APIClient()
        claims = {'sub': str(uid), 'iss': ISSUER + '/auth/v1', 'aud': 'authenticated',
                  'exp': timezone.now() + timedelta(minutes=5), **extra}
        client.credentials(HTTP_AUTHORIZATION='Bearer ' + jwt.encode(claims, SECRET, algorithm='HS256'))
        return client

    def test_session_validation(self):
        self.assertEqual(APIClient().get('/api/me/').status_code, 401)
        for claims in [{'exp': 0}, {'aud': 'wrong'}, {'iss': 'https://wrong.example'}]:
            self.assertEqual(self.as_user(self.admin.pk, **claims).get('/api/me/').status_code, 401)
        self.assertEqual(self.as_user(uuid.uuid4(), role='admin').get('/api/me/').status_code, 403)
        response = self.manager.get('/api/me/')
        self.assertEqual(response.data['data']['role'], 'admin')
        self.assertIn('no-store', response['Cache-Control'])

    @patch('school.accounts.confirmed_user')
    def test_verified_first_sign_in_and_repeat_login(self, confirmed):
        for record, role in [(self.teacher, 'instructor'), (self.student, 'learner')]:
            uid = confirmed.return_value = uuid.uuid4()
            client = self.as_user(uid, email=record.email.upper())
            self.assertEqual(client.get('/api/me/').status_code, 403)
            response = client.post('/api/me/', {'role': role}, format='json')
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data['data'], {'name': record.name, 'role': role})
            confirmed.assert_called_with(record.email.upper())
            record.refresh_from_db()
            self.assertEqual(record.user_id, uid)
            self.assertEqual(client.get('/api/me/').status_code, 200)
            self.assertEqual(client.post('/api/me/', {'role': role}).status_code, 200)
            self.assertEqual(client.get(f'/api/{role}/dashboard/').status_code, 200)
            self.assertEqual(client.get('/api/admin/dashboard/').status_code, 403)
            other = 'learner' if role == 'instructor' else 'instructor'
            self.assertEqual(client.post('/api/me/', {'role': other}).status_code, 403)
            self.assertEqual(client.get(f'/api/{other}/dashboard/').status_code, 403)

    @patch('school.accounts.confirmed_user')
    def test_self_link_requires_current_verified_owner_and_matching_role(self, confirmed):
        uid = uuid.uuid4()
        client = self.as_user(uid, email=self.student.email)
        data = {'role': 'learner'}
        self.assertEqual(APIClient().post('/api/me/', data).status_code, 401)
        self.assertEqual(client.post('/api/me/', {'role': 'admin'}).status_code, 400)
        self.assertEqual(self.manager.post('/api/me/', data).status_code, 403)
        self.assertEqual(self.as_user(uid).post('/api/me/', data).status_code, 403)
        confirmed.return_value = uuid.uuid4()
        self.assertEqual(client.post('/api/me/', data).status_code, 403)
        confirmed.return_value = uid
        spoofed = {'role': 'instructor', 'email': self.teacher.email, 'user_id': str(uid)}
        self.assertEqual(client.post('/api/me/', spoofed).status_code, 403)
        confirmed.assert_called_with(self.student.email)
        confirmed.side_effect = ValidationError('Unconfirmed email')
        self.assertEqual(client.post('/api/me/', data).status_code, 403)
        self.assertFalse(Profile.objects.filter(pk=uid).exists())

    @patch('school.accounts.confirmed_user')
    def test_block_ambiguous_inactive_or_claimed_records(self, confirmed):
        uid = confirmed.return_value = uuid.uuid4()
        client = self.as_user(uid, email=self.teacher.email)
        for fields in [{'is_active': False}, {'is_active': True, 'user_id': uuid.uuid4()}]:
            Instructor.objects.filter(pk=self.teacher.pk).update(**fields)
            self.assertEqual(client.post('/api/me/', {'role': 'instructor'}).status_code, 403)
        Instructor.objects.filter(pk=self.teacher.pk).update(user_id=None)
        Instructor.objects.create(name='Duplicate', email=self.teacher.email.upper(), phone='123')
        self.assertEqual(client.post('/api/me/', {'role': 'instructor'}).status_code, 403)
        self.assertFalse(Profile.objects.filter(pk=uid).exists())

    @patch('school.accounts.confirmed_user')
    def test_admin_unlink_prevents_automatic_relink(self, confirmed):
        uid = confirmed.return_value = uuid.uuid4()
        client = self.as_user(uid, email=self.student.email)
        url = f'/api/admin/learners/{self.student.pk}/account/'
        self.assertEqual(client.post('/api/me/', {'role': 'learner'}).status_code, 200)
        self.assertEqual(self.manager.delete(url + '?user=' + str(uid)).status_code, 200)
        self.assertEqual(client.post('/api/me/', {'role': 'learner'}).status_code, 403)
        self.assertEqual(self.manager.post(url, {'email': self.student.email}).status_code, 200)
        self.assertEqual(client.get('/api/learner/dashboard/').status_code, 200)

    @patch('school.authentication.connection')
    @patch('school.authentication.active_session')
    def test_revoked_session(self, active, db):
        db.vendor = 'postgresql'
        self.assertEqual(self.manager.get('/api/me/').status_code, 401)
        session = uuid.uuid4()
        client = self.as_user(self.admin.pk, session_id=str(session))
        active.return_value = False
        self.assertEqual(client.get('/api/me/').status_code, 401)
        active.assert_called_once_with(self.admin.pk, session)
        active.return_value = True
        self.assertEqual(client.get('/api/me/').status_code, 200)

    @patch('school.accounts.confirmed_user')
    def test_link_deactivate_and_revoke(self, confirmed):
        for record, role in [(self.teacher, 'instructor'), (self.student, 'learner')]:
            uid = confirmed.return_value = uuid.uuid4()
            client = self.as_user(uid, role='admin')
            url = f'/api/admin/{role}s/{record.pk}/account/'
            data = {'email': record.email}
            self.assertEqual(client.post(url, data).status_code, 403)
            self.assertEqual(self.manager.post(url, data).status_code, 200)
            confirmed.assert_called_with(record.email)
            self.assertEqual(client.get('/api/me/').data['data']['role'], role)
            self.assertEqual(self.manager.patch(f'/api/admin/{role}s/{record.pk}/',
                                                {'email': 'new@example.com'}).status_code, 400)
            self.assertEqual(client.get('/api/admin/dashboard/').status_code, 403)
            self.assertEqual(client.get(f'/api/{role}/dashboard/').status_code, 200)
            type(record).objects.filter(pk=record.pk).update(is_active=False)
            self.assertEqual(client.get('/api/me/').status_code, 403)
            self.assertEqual(client.get(f'/api/{role}/dashboard/').status_code, 403)
            self.assertEqual(self.manager.delete(url + '?user=' + str(uid)).status_code, 200)
            self.assertFalse(Profile.objects.filter(pk=uid).exists())
            record.refresh_from_db()
            self.assertIsNone(record.user_id)

    @patch('school.accounts.confirmed_user')
    def test_existing_account_and_stale_email(self, confirmed):
        url = f'/api/admin/instructors/{self.teacher.pk}/account/'
        self.assertEqual(self.manager.post(url, {'email': 'other@example.com'}).status_code, 400)
        confirmed.assert_not_called()
        confirmed.return_value = self.admin.pk
        self.assertEqual(self.manager.post(url, {'email': self.teacher.email}).status_code, 400)
        self.assertEqual(Profile.objects.get(pk=self.admin.pk).role, 'admin')
        self.teacher.refresh_from_db()
        self.assertIsNone(self.teacher.user_id)
