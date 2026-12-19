import uuid
from datetime import timedelta
from unittest.mock import patch

import jwt
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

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
