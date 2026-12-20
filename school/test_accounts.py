import uuid
from datetime import timedelta
from unittest.mock import patch

import jwt
from django.test import TestCase, override_settings
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.exceptions import ValidationError

from .models import Course, Instructor, Learner, LessonSlot, Profile, SchoolLogin


SECRET = 'unit-test-only-supabase-secret-for-account-tests'
ISSUER = 'https://test.supabase.co'


@override_settings(SUPABASE_URL=ISSUER, SUPABASE_JWT_ALGORITHM='HS256', SUPABASE_JWT_SECRET=SECRET)
class AccountTests(TestCase):
    def setUp(self):
        cache.delete('throttle_school_login_127.0.0.1')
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

    def test_public_registration_immediate_and_repeat_sign_in(self):
        for role in ('instructor', 'learner'):
            client = APIClient()
            data = {'role': role, 'name': 'New User', 'email': role+'@example.org',
                    'password': 'my-own-test-password'}
            response = client.post('/api/auth/register/', data, format='json')
            self.assertEqual(response.status_code, 201, response.data)
            account = response.data['data']
            self.assertFalse(account['linked'])
            self.assertEqual(account['role'], role)
            self.assertEqual(account['name'], data['name'])
            self.assertNotIn('password', account)
            client.credentials(HTTP_AUTHORIZATION='Bearer '+account['access_token'])
            self.assertEqual(client.get('/api/me/').data['data']['email'], data['email'])
            self.assertEqual(client.get('/api/admin/dashboard/').status_code, 403)
            self.assertEqual(client.post('/api/auth/sign-out/', {}, format='json').status_code, 200)
            client.credentials()
            data.pop('name')
            again = client.post('/api/auth/sign-in/', data, format='json')
            self.assertEqual(again.status_code, 200, again.data)
            self.assertEqual(again.data['data']['account_code'], account['account_code'])
            self.assertNotEqual(again.data['data']['access_token'], account['access_token'])

    def test_first_booking_enrols_only_on_success(self):
        client = APIClient()
        data = {'role': 'learner', 'name': 'New Student', 'email': 'new@example.org',
                'password': 'test-booking-password'}
        login = client.post('/api/auth/register/', data, format='json').data['data']
        client.credentials(HTTP_AUTHORIZATION='Bearer '+login['access_token'])
        course = Course.objects.create(name='Bike', fee=750, duration=45, total_lessons=6)
        retired = Course.objects.create(name='Old', fee=500, duration=30, total_lessons=5, is_active=False)
        catalog = '/api/learner/courses/'
        self.assertEqual(self.manager.get(catalog).status_code, 403)
        result = client.get(catalog).data['data']
        self.assertIsNone(result['current_course'])
        self.assertEqual([c['name'] for c in result['courses']], ['Bike', 'Car'])
        slot = LessonSlot.objects.create(instructor=self.teacher, lesson_date=timezone.localdate()+timedelta(days=1),
                                         start_time='09:00', end_time='09:45')
        slots = client.get('/api/learner/slots/available/?page_size=5').data['data']
        self.assertEqual(slots['results'][0]['id'], str(slot.pk))
        path = f'/api/learner/slots/{slot.pk}/book/'
        choice = {'course': str(course.pk), 'fee': '750.00'}
        for bad in [{}, {'course': str(retired.pk), 'fee': '500.00'}, {**choice, 'fee': '1.00'}]:
            self.assertEqual(client.post(path, bad, format='json').status_code, 400)
        slot.status = 'cancelled'
        slot.save()
        self.assertEqual(client.post(path, choice, format='json').status_code, 400)
        self.assertFalse(Learner.objects.filter(email=data['email']).exists())
        slot.status = 'available'
        slot.save()
        response = client.post(path, choice, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        slot.refresh_from_db()
        self.assertEqual(slot.learner.course, course)
        self.assertEqual(slot.learner.email, data['email'])
        self.assertTrue(client.get('/api/me/').data['data']['linked'])
        self.assertEqual(client.get(catalog).data['data']['current_course'], str(course.pk))
        self.assertEqual(client.get('/api/learner/dashboard/').data['data']['outstanding_balance'], '750.00')
        self.assertEqual(client.post(path, choice, format='json').status_code, 400)
        self.assertEqual(Learner.objects.filter(email=data['email']).count(), 1)

    def test_registration_rejects_duplicates_or_admin_and_invalid_fields(self):
        client = APIClient()
        data = {'name': 'New user', 'email': 'new@example.org', 'role': 'learner',
                'password': 'first-gear-test-password'}
        self.assertEqual(client.post('/api/auth/register/', data, format='json').status_code, 201)
        for changes in ({'role': 'admin', 'email': 'another@example.org'},
                        {'email': 'NEW@example.org', 'role': 'instructor'},
                        {'email': self.admin.email}, {'name': ' '}, {'email': 'invalid'},
                        {'password': 'short'}, {'password': ' '*15}):
            result = client.post('/api/auth/register/', {**data, **changes}, format='json')
            self.assertEqual(result.status_code, 400, result.data)
        self.assertEqual(SchoolLogin.objects.count(), 1)

    def test_registration_does_not_claim_existing_records(self):
        for record, role in [(self.teacher, 'instructor'), (self.student, 'learner')]:
            client = APIClient()
            data = {'role': role, 'name': record.name, 'email': record.email, 'password': 'test-registration-password'}
            login = client.post('/api/auth/register/', data, format='json').data['data']
            client.credentials(HTTP_AUTHORIZATION='Bearer '+login['access_token'])
            record.refresh_from_db()
            self.assertIsNone(record.user_id)
            dashboard = f'/api/{role}/dashboard/'
            self.assertEqual(client.get(dashboard).status_code, 403)
            url = f'/api/admin/{role}s/{record.pk}/account/'
            link = {'email': record.email, 'account_code': login['account_code']}
            self.assertEqual(client.post(url, link, format='json').status_code, 403)
            wrong = {**link, 'account_code': 'invalid'}
            self.assertEqual(self.manager.post(url, wrong, format='json').status_code, 400)
            self.assertEqual(self.manager.post(url, link, format='json').status_code, 200)
            self.assertTrue(client.get('/api/me/').data['data']['linked'])
            self.assertEqual(client.get(dashboard).status_code, 200)

    def test_school_password_sign_in_both_roles(self):
        for record, role in [(self.teacher, 'instructor'), (self.student, 'learner')]:
            url = f'/api/admin/{role}s/{record.pk}/account/'
            body = {'email': record.email, 'password': 'long-enough-test-password'}
            client = APIClient()
            self.assertEqual(client.patch(url, body, format='json').status_code, 401)
            self.assertEqual(self.manager.patch(url, body, format='json').status_code, 200)
            record.refresh_from_db()
            login = SchoolLogin.objects.get(pk=record.user_id)
            self.assertNotEqual(login.password_hash, body['password'])
            listing = self.manager.get(f'/api/admin/{role}s/').data['data']['results'][0]
            self.assertTrue(listing['has_password'])
            self.assertNotIn('password_hash', listing)
            other = 'learner' if role == 'instructor' else 'instructor'
            def sign_in(**changes):
                return client.post('/api/auth/sign-in/', {**body, 'role': role, **changes}, format='json')
            self.assertEqual(sign_in(role=other).status_code, 400)
            self.assertEqual(sign_in(password='wrong').status_code, 400)
            response = sign_in(email=record.email.upper())
            self.assertEqual(response.status_code, 200, response.data)
            token = response.data['data']['access_token']
            client.credentials(HTTP_AUTHORIZATION='Bearer ' + token)
            self.assertEqual(client.get('/api/me/').data['data']['role'], role)
            self.assertEqual(client.get(f'/api/{role}/dashboard/').status_code, 200)
            self.assertEqual(client.get(f'/api/{other}/dashboard/').status_code, 403)
            self.assertEqual(client.get('/api/admin/dashboard/').status_code, 403)
            self.assertEqual(client.patch(url, body, format='json').status_code, 403)
            self.assertEqual(client.post('/api/auth/sign-out/', {}, format='json').status_code, 200)
            self.assertEqual(client.get('/api/me/').status_code, 401)

    def test_school_access_reset_and_unlink(self):
        url = f'/api/admin/learners/{self.student.pk}/account/'
        body = {'email': self.student.email, 'password': 'first-test-password'}
        self.assertEqual(self.manager.patch(url, {**body, 'password': 'short'}, format='json').status_code, 400)
        self.assertEqual(self.manager.patch(url, body, format='json').status_code, 200)
        self.student.refresh_from_db()
        client = APIClient()
        data = {**body, 'role': 'learner'}
        token = client.post('/api/auth/sign-in/', data, format='json').data['data']['access_token']
        client.credentials(HTTP_AUTHORIZATION='Bearer ' + token)
        uid = str(self.student.user_id)
        reset = {**body, 'user_id': uid, 'password': 'different-test-password'}
        self.assertEqual(self.manager.patch(url, reset, format='json').status_code, 200)
        self.assertEqual(client.get('/api/me/').status_code, 401)
        self.assertEqual(client.post('/api/auth/sign-in/', data, format='json').status_code, 400)
        self.assertEqual(self.manager.delete(url+'?user='+uid).status_code, 200)
        self.assertTrue(SchoolLogin.objects.filter(pk=uid, session_digest=None).exists())
        data['password'] = reset['password']
        response = client.post('/api/auth/sign-in/', data, format='json')
        self.assertFalse(response.data['data']['linked'])
        self.assertTrue(Learner.objects.filter(pk=self.student.pk, user_id=None).exists())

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
