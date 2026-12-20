import uuid
from datetime import timedelta
from unittest.mock import patch
import jwt
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from .models import Profile, Course, Instructor, Learner, LessonSlot, Payment

@override_settings(SUPABASE_URL='https://example.supabase.co', SUPABASE_JWT_ALGORITHM='HS256', SUPABASE_JWT_SECRET='a-test-secret-that-is-long-enough-123')
class ApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = Profile.objects.create(id=uuid.uuid4(), name='Admin', email='admin@example.com', role='admin')
        self.course = Course.objects.create(name='Car', fee=1000, duration=45, total_lessons=10)
        self.instructor = Instructor.objects.create(name='Teacher', phone='123')
        self.learner = Learner.objects.create(name='Student', phone='456', address='Home', course=self.course, joined_date=timezone.localdate())
        self.authenticate(self.admin)
    def authenticate(self, profile):
        token = jwt.encode({'sub': str(profile.id), 'iss': 'https://example.supabase.co/auth/v1', 'aud': 'authenticated', 'exp': timezone.now() + timedelta(hours=1)}, 'a-test-secret-that-is-long-enough-123', algorithm='HS256')
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + token)
    def test_authentication(self):
        self.client.credentials()
        self.assertEqual(self.client.get('/api/admin/dashboard/').status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer invalid')
        self.assertEqual(self.client.get('/api/admin/dashboard/').status_code, 401)
        self.authenticate(self.admin)
        self.assertEqual(self.client.get('/api/admin/dashboard/').status_code, 200)
        profile = Profile.objects.create(id=uuid.uuid4(), name='Learner', email='l@example.com', role='learner')
        self.authenticate(profile)
        self.assertEqual(self.client.get('/api/admin/dashboard/').status_code, 403)
    def test_crud(self):
        r = self.client.post('/api/admin/courses/', {'name':'Bike', 'fee':'500.00', 'duration':30, 'total_lessons':10}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        r = self.client.post('/api/admin/instructors/', {'name':'New instructor','phone':'5550000000'}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        r = self.client.post('/api/admin/learners/', {'name':'New student','phone':'1230000000','address':'Home','course':str(self.course.id),'joined_date':'2026-01-01'}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        learner_id = r.data['data']['id']
        r = self.client.patch('/api/admin/learners/' + learner_id + '/', {'phone':'9990000000'}, format='json')
        self.assertEqual(r.data['data']['phone'], '9990000000')
        self.assertEqual(self.client.delete('/api/admin/learners/' + learner_id + '/').status_code, 200)
        self.assertFalse(Learner.objects.get(pk=learner_id).is_active)
    def test_learner_course_filter(self):
        r = self.client.get('/api/admin/learners/', {'course': 'invalid-uuid'})
        self.assertEqual(r.status_code, 400)
        self.assertIn('course', r.data['errors'])
        r = self.client.get('/api/admin/learners/', {'course': str(self.course.id)})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['data']['count'], 1)
        r = self.client.get('/api/admin/learners/', {'course': str(uuid.uuid4())})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['data']['count'], 0)
    def test_slots_and_conflicts(self):
        slot = {'instructor': str(self.instructor.id), 'lesson_date': str(timezone.localdate() + timedelta(days=2)), 'start_time':'10:00', 'end_time':'11:00'}
        r = self.client.post('/api/admin/slots/', slot, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        slot_id = r.data['data']['id']
        slot['start_time'] = '10:30'
        self.assertEqual(self.client.post('/api/admin/slots/', slot, format='json').status_code, 400)
        path = '/api/admin/slots/' + slot_id + '/assign-learner/'
        self.assertEqual(self.client.post(path, {'learner': str(self.learner.id)}, format='json').status_code, 200)
        self.assertEqual(self.client.post(path, {'learner': str(self.learner.id)}, format='json').status_code, 400)
        other = Instructor.objects.create(name='Other', phone='987')
        slot['instructor'] = str(other.id)
        r = self.client.post('/api/admin/slots/', slot, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(self.client.post('/api/admin/slots/' + r.data['data']['id'] + '/assign-learner/', {'learner':str(self.learner.id)}, format='json').status_code, 400)
    def test_book_while_creating_or_editing_a_slot(self):
        data = {'instructor': str(self.instructor.pk), 'learner': str(self.learner.pk),
                'lesson_date': str(timezone.localdate()+timedelta(days=1)),
                'start_time': '10:00', 'end_time': '10:45'}
        path = '/api/admin/slots/'
        response = self.client.post(path, data, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['data']['status'], 'booked')
        self.assertEqual(response.data['data']['learner_name'], self.learner.name)
        other = Instructor.objects.create(name='Other', phone='987')
        data['instructor'] = str(other.pk)
        self.assertEqual(self.client.post(path, data, format='json').status_code, 400)
        self.assertEqual(LessonSlot.objects.count(), 1)
        opened = self.client.post(path, {**data, 'learner': None}, format='json').data['data']
        self.assertEqual(opened['status'], 'available')
        detail = path+opened['id']+'/'
        self.assertEqual(self.client.patch(detail, {'learner':data['learner']}, format='json').status_code, 400)
        self.assertEqual(self.client.get(detail).data['data']['status'], 'available')
        change = {'learner': data['learner'], 'start_time':'11:00', 'end_time':'11:45'}
        self.learner.is_active = False
        self.learner.save()
        self.assertEqual(self.client.patch(detail, change, format='json').status_code, 400)
        self.learner.is_active = True
        self.learner.save()
        edited = self.client.patch(detail, change, format='json')
        self.assertEqual(edited.data['data']['status'], 'booked')
        self.assertEqual(self.client.patch(detail, {'learner':None}, format='json').status_code, 400)
        self.learner.refresh_from_db()
        self.assertIsNone(self.learner.instructor_id)

    def test_payment_retry_and_separate_instalment(self):
        url = '/api/admin/payments/'
        data = {'learner': str(self.learner.pk), 'amount': '250.00',
                'payment_method': 'upi', 'payment_date': str(timezone.localdate())}
        key = str(uuid.uuid4())

        def submit(reference, **changes):
            return self.client.post(url, {**data, **changes}, format='json',
                                    HTTP_IDEMPOTENCY_KEY=reference)

        first = submit(key)
        self.assertEqual(first.status_code, 201, first.data)
        retry = submit(key)
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(retry.data['data']['id'], first.data['data']['id'])
        self.assertNotIn('request_id', retry.data['data'])
        self.assertEqual(submit(key, amount='260.00').status_code, 400)
        self.assertEqual(submit('invalid').status_code, 400)
        self.assertEqual(self.client.post(url, data, format='json').status_code, 400)
        self.assertEqual(submit(str(uuid.uuid4())).status_code, 201)
        self.assertEqual(Payment.objects.count(), 2)
        self.assertEqual(float(self.client.get(url+'summary/').data['data']['outstanding_fees']), 500)

    def test_admin_lesson_time_and_course_transfer(self):
        today = timezone.localdate()
        data = {'instructor': str(self.instructor.pk), 'lesson_date': str(today - timedelta(days=1)),
                'start_time': '10:00', 'end_time': '11:00'}
        self.assertEqual(self.client.post('/api/admin/slots/', data, format='json').status_code, 400)
        lesson = LessonSlot.objects.create(instructor=self.instructor, learner=self.learner,
            lesson_date=today + timedelta(days=1), start_time='10:00', end_time='11:00', status='booked')
        url = f'/api/admin/slots/{lesson.pk}/complete/'
        self.assertEqual(self.client.patch(url, {}, format='json').status_code, 400)
        lesson.lesson_date = today - timedelta(days=1)
        lesson.save(update_fields=['lesson_date'])
        self.assertEqual(self.client.patch(url, {}, format='json').status_code, 200)
        self.assertEqual(self.client.patch(url, {}, format='json').status_code, 400)
        course = Course.objects.create(name='Bike', fee=1000, duration=45, total_lessons=10)
        response = self.client.patch(f'/api/admin/learners/{self.learner.pk}/',
                                     {'course': str(course.pk)}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('course', response.data['errors'])

    def test_payments_and_dashboard(self):
        payment = {'learner': str(self.learner.id), 'amount':'400.00', 'payment_date': str(timezone.localdate()), 'payment_method':'upi'}
        r = self.client.post('/api/admin/payments/', payment, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        payment['amount'] = '700.00'
        self.assertEqual(self.client.post('/api/admin/payments/', payment, format='json').status_code, 400)
        r = self.client.get('/api/admin/learners/' + str(self.learner.id) + '/payments/')
        self.assertEqual(r.data['data']['balance'], '600.00')
        r = self.client.get('/api/admin/dashboard/')
        self.assertEqual(r.data['data']['total_learners'], 1)
        self.assertEqual(r.data['data']['total_revenue'], '400')
        self.assertEqual(r.data['data']['outstanding_fees'], '600')


@override_settings(SUPABASE_URL='https://example.supabase.co', SUPABASE_JWT_ALGORITHM='HS256', SUPABASE_JWT_SECRET='a-test-secret-that-is-long-enough-123')
class InstructorApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.profile = Profile.objects.create(id=uuid.uuid4(), name='Instructor', email='i@example.com', role='instructor')
        self.instructor = Instructor.objects.create(user_id=self.profile.id, name='Teacher', phone='123')
        self.other = Instructor.objects.create(name='Other', phone='456')
        self.course = Course.objects.create(name='Car', fee=1000, duration=45, total_lessons=10)
        self.learner = Learner.objects.create(name='Student', phone='789', address='Home', course=self.course, instructor=self.instructor, joined_date=timezone.localdate())
        self.lesson = LessonSlot.objects.create(instructor=self.instructor, learner=self.learner, lesson_date=timezone.localdate(), start_time='10:00', end_time='11:00', status='booked')
        self.other_lesson = LessonSlot.objects.create(instructor=self.other, learner=self.learner, lesson_date=timezone.localdate(), start_time='12:00', end_time='13:00', status='booked')
        self.authenticate(self.profile)

    def authenticate(self, profile):
        token = jwt.encode({'sub': str(profile.id), 'iss': 'https://example.supabase.co/auth/v1', 'aud': 'authenticated', 'exp': timezone.now() + timedelta(hours=1)}, 'a-test-secret-that-is-long-enough-123', algorithm='HS256')
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + token)

    def test_authentication_and_permissions(self):
        self.client.credentials()
        self.assertEqual(self.client.get('/api/instructor/dashboard/').status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer invalid')
        self.assertEqual(self.client.get('/api/instructor/dashboard/').status_code, 401)
        admin = Profile.objects.create(id=uuid.uuid4(), name='Admin', email='a@example.com', role='admin')
        self.authenticate(admin)
        self.assertEqual(self.client.get('/api/instructor/dashboard/').status_code, 403)
        unlinked = Profile.objects.create(id=uuid.uuid4(), name='Unlinked', email='u@example.com', role='instructor')
        self.authenticate(unlinked)
        self.assertEqual(self.client.get('/api/instructor/dashboard/').status_code, 403)
        self.authenticate(self.profile)
        data = self.client.get('/api/instructor/dashboard/').data['data']
        self.assertEqual((data['instructor_name'], data['todays_lessons'], data['total_assigned_learners']), ('Teacher', 1, 1))

    def test_dashboard_roster_includes_assignments_and_upcoming_bookings_only_for_this_teacher(self):
        tomorrow = timezone.localdate() + timedelta(days=1)
        def student(name, teacher=None):
            return Learner.objects.create(name=name, instructor=teacher, course=self.course,
                phone='123', address='Home', joined_date=timezone.localdate())
        student('Assigned without a lesson', self.instructor)
        for name, teacher, status in [('Karthik', self.instructor, 'booked'),
                                       ('Cancelled only', self.instructor, 'cancelled'),
                                       ('Unrelated', self.other, 'booked')]:
            LessonSlot.objects.create(learner=student(name), instructor=teacher, status=status,
                                      lesson_date=tomorrow, start_time='09:00', end_time='09:45')
        data = self.client.get('/api/instructor/dashboard/').data['data']
        roster = {row['name']:row for row in data['learners']}
        self.assertEqual(set(roster), {'Student','Karthik','Assigned without a lesson'})
        self.assertEqual(data['total_assigned_learners'], 2)
        self.assertIsNone(roster['Assigned without a lesson']['next_lesson'])
        self.assertFalse(roster['Karthik']['assigned'])
        self.assertEqual(roster['Karthik']['next_lesson']['lesson_date'], tomorrow)

    def test_lesson_access_and_filters(self):
        response = self.client.get('/api/instructor/lessons/', {'date': str(timezone.localdate()), 'status': 'booked'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['data']['count'], 1)
        self.assertEqual(response.data['data']['results'][0]['learner_phone'], '789')
        self.assertEqual(response.data['data']['results'][0]['course_name'], 'Car')
        self.assertEqual(self.client.get(f'/api/instructor/lessons/{self.lesson.id}/').status_code, 200)
        self.assertEqual(self.client.get(f'/api/instructor/lessons/{self.other_lesson.id}/').status_code, 404)
        self.assertEqual(self.client.patch(f'/api/instructor/lessons/{self.other_lesson.id}/complete/', {}, format='json').status_code, 404)
        self.assertEqual(self.client.patch(f'/api/instructor/lessons/{self.other_lesson.id}/progress/', {'progress_note': 'x'}, format='json').status_code, 404)
        self.assertEqual(self.client.get('/api/instructor/lessons/', {'date': 'invalid'}).status_code, 400)
        self.assertEqual(self.client.get('/api/instructor/lessons/', {'status': 'invalid'}).status_code, 400)

    def test_complete_and_progress(self):
        self.lesson.lesson_date = timezone.localdate() - timedelta(days=1)
        self.lesson.save(update_fields=['lesson_date'])
        path = f'/api/instructor/lessons/{self.lesson.id}/'
        self.assertEqual(self.client.patch(path + 'progress/', {'progress_note': 'Practised parking.'}, format='json').status_code, 200)
        self.assertEqual(self.client.patch(path + 'progress/', {'progress_note': 'x', 'status': 'completed'}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(path + 'complete/', {}, format='json').status_code, 200)
        self.assertEqual(self.client.patch(path + 'complete/', {}, format='json').status_code, 400)
        self.lesson.refresh_from_db()
        self.assertEqual((self.lesson.status, self.lesson.progress_note), ('completed', 'Practised parking.'))

    def test_insights_follow_the_learner_across_lessons(self):
        base = '/api/instructor/lessons/'
        path = f'{base}{self.lesson.pk}/insight/'
        self.lesson.status = 'completed'
        self.lesson.progress_note = 'Good start.'
        self.lesson.save()
        response = self.client.patch(path, {'insight': '  Practise clutch control.  '}, format='json')
        self.assertEqual(response.status_code, 200)
        next_lesson = LessonSlot.objects.create(
            instructor=self.instructor, learner=self.learner, status='booked',
            lesson_date=timezone.localdate() + timedelta(days=2), start_time='10:00', end_time='11:00')
        next_path = f'{base}{next_lesson.pk}/'
        self.assertEqual(self.client.get(next_path).data['data']['insight'], 'Practise clutch control.')
        self.client.patch(next_path + 'insight/', {'insight': 'Hill starts'}, format='json')
        rows = self.client.get(base).data['data']['results']
        self.assertEqual([row['insight'] for row in rows], ['Hill starts', 'Hill starts'])
        self.assertEqual(rows[0]['progress_note'], 'Good start.')
        self.client.patch(path, {'insight': '  '}, format='json')
        self.assertIsNone(self.client.get(next_path).data['data']['insight'])

    def test_insights_are_private_and_limited_to_own_lessons(self):
        base = '/api/instructor/lessons/'
        path = f'{base}{self.lesson.pk}/insight/'
        note = {'insight': 'Clutch control'}
        self.assertEqual(self.client.patch(path, note, format='json').status_code, 200)
        for data in [{}, {'insight': 'x' * 1001}, {**note, 'learner_id': str(uuid.uuid4())}]:
            self.assertEqual(self.client.patch(path, data, format='json').status_code, 400)
        other_path = f'{base}{self.other_lesson.pk}/'
        self.assertEqual(self.client.patch(other_path + 'insight/', note, format='json').status_code, 404)
        for status in ['available', 'cancelled']:
            self.lesson.status = status
            if status == 'available':
                self.lesson.learner = None
            self.lesson.save()
            self.assertEqual(self.client.patch(path, note, format='json').status_code, 400)
        second = Profile.objects.create(id=uuid.uuid4(), name='Other', email='o@example.com', role='instructor')
        self.other.user_id = second.pk
        self.other.save()
        self.authenticate(second)
        self.assertIsNone(self.client.get(other_path).data['data']['insight'])
        student = Profile.objects.create(id=uuid.uuid4(), name='Student', email='s@example.com', role='learner')
        self.learner.user_id = student.pk
        self.learner.save()
        self.authenticate(student)
        self.assertEqual(self.client.patch(path, note, format='json').status_code, 403)
        self.assertNotIn('insight', self.client.get('/api/learner/lessons/').data['data']['results'][0])

    def test_cannot_modify_admin_records(self):
        self.assertEqual(self.client.patch(f'/api/admin/learners/{self.learner.id}/', {'name': 'Changed'}, format='json').status_code, 403)
        self.assertEqual(self.client.post('/api/admin/payments/', {'learner': str(self.learner.id), 'amount': '1'}, format='json').status_code, 403)
        self.assertEqual(self.client.patch(f'/api/instructor/lessons/{self.lesson.id}/', {'instructor': str(self.other.id)}, format='json').status_code, 405)


@override_settings(SUPABASE_URL='https://example.supabase.co', SUPABASE_JWT_ALGORITHM='HS256', SUPABASE_JWT_SECRET='a-test-secret-that-is-long-enough-123')
class LearnerApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.profile = Profile.objects.create(id=uuid.uuid4(), name='Learner', email='learner@example.com', role='learner')
        self.course = Course.objects.create(name='Car', fee=1000, duration=45, total_lessons=10)
        self.instructor = Instructor.objects.create(name='Teacher', phone='123')
        self.learner = Learner.objects.create(user_id=self.profile.id, name='Student', phone='456', address='Home', course=self.course, joined_date=timezone.localdate())
        self.other = Learner.objects.create(name='Other', phone='789', address='Home', course=self.course, joined_date=timezone.localdate())
        self.future = timezone.localdate() + timedelta(days=2)
        self.slot = LessonSlot.objects.create(instructor=self.instructor, lesson_date=self.future, start_time='10:00', end_time='11:00')
        self.authenticate(self.profile)

    def authenticate(self, profile):
        token = jwt.encode({'sub': str(profile.id), 'iss': 'https://example.supabase.co/auth/v1', 'aud': 'authenticated', 'exp': timezone.now() + timedelta(hours=1)}, 'a-test-secret-that-is-long-enough-123', algorithm='HS256')
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + token)

    def test_past_slot_is_hidden_and_cannot_be_booked(self):
        self.slot.lesson_date = timezone.localdate() - timedelta(days=1)
        self.slot.save(update_fields=['lesson_date'])
        self.assertEqual(self.client.get('/api/learner/slots/available/').data['data']['count'], 0)
        response = self.client.post(f'/api/learner/slots/{self.slot.pk}/book/', {}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_payment_history_second_page_keeps_totals(self):
        Payment.objects.bulk_create([
            Payment(learner=self.learner, payment_date=timezone.localdate(), amount=10, payment_method='cash')
            for _ in range(21)
        ])
        page = self.client.get('/api/learner/payments/?page=2').data['data']
        self.assertEqual(page['count'], 21)
        self.assertEqual(len(page['payments']), 1)
        self.assertEqual(float(page['total_paid']), 210)
        self.assertIsNotNone(page['previous'])
        self.assertIsNone(page['next'])

    def test_authentication_and_roles(self):
        self.client.credentials()
        self.assertEqual(self.client.get('/api/learner/dashboard/').status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer invalid')
        self.assertEqual(self.client.get('/api/learner/dashboard/').status_code, 401)
        admin = Profile.objects.create(id=uuid.uuid4(), name='Admin', email='admin2@example.com', role='admin')
        self.authenticate(admin)
        self.assertEqual(self.client.get('/api/learner/dashboard/').status_code, 403)
        unlinked = Profile.objects.create(id=uuid.uuid4(), name='Unlinked', email='unlinked@example.com', role='learner')
        self.authenticate(unlinked)
        self.assertEqual(self.client.get('/api/learner/dashboard/').status_code, 403)
        self.authenticate(self.profile)
        self.assertEqual(self.client.get('/api/learner/dashboard/').status_code, 200)
        self.assertEqual(self.client.get('/api/admin/dashboard/').status_code, 403)
        self.assertEqual(self.client.get('/api/instructor/dashboard/').status_code, 403)

    def test_available_booking_and_conflicts(self):
        inactive = Instructor.objects.create(name='Inactive', phone='111', is_active=False)
        hidden = LessonSlot.objects.create(instructor=inactive, lesson_date=self.future, start_time='10:00', end_time='11:00')
        response = self.client.get('/api/learner/slots/available/', {'date': str(self.future)})
        self.assertEqual(response.data['data']['count'], 1)
        self.assertEqual(response.data['data']['results'][0]['id'], str(self.slot.id))
        self.assertEqual(self.client.get('/api/learner/slots/available/', {'date': 'bad'}).status_code, 400)
        self.assertEqual(self.client.post(f'/api/learner/slots/{hidden.id}/book/').status_code, 400)
        path = f'/api/learner/slots/{self.slot.id}/book/'
        self.assertEqual(self.client.post(path, {'learner': str(self.other.id)}, format='json').status_code, 400)
        self.assertEqual(self.client.post(path).status_code, 200)
        self.assertEqual(self.client.post(path).status_code, 400)
        self.slot.refresh_from_db()
        self.assertEqual(self.slot.learner_id, self.learner.id)
        other_instructor = Instructor.objects.create(name='Other teacher', phone='222')
        overlap = LessonSlot.objects.create(instructor=other_instructor, lesson_date=self.future, start_time='10:30', end_time='11:30')
        self.assertEqual(self.client.post(f'/api/learner/slots/{overlap.id}/book/').status_code, 400)

    def test_cancel_and_isolation(self):
        other_slot = LessonSlot.objects.create(instructor=self.instructor, learner=self.other, lesson_date=self.future, start_time='12:00', end_time='13:00', status='booked', progress_note='Private')
        self.assertEqual(self.client.post(f'/api/learner/slots/{other_slot.id}/cancel/').status_code, 404)
        self.assertEqual(self.client.post(f'/api/learner/slots/{self.slot.id}/book/').status_code, 200)
        self.assertEqual(self.client.post(f'/api/learner/slots/{self.slot.id}/cancel/').status_code, 200)
        self.slot.refresh_from_db()
        self.assertEqual(self.slot.status, 'cancelled')
        past = LessonSlot.objects.create(instructor=self.instructor, learner=self.learner, lesson_date=timezone.localdate() - timedelta(days=1), start_time='10:00', end_time='11:00', status='booked')
        completed = LessonSlot.objects.create(instructor=self.instructor, learner=self.learner, lesson_date=self.future, start_time='14:00', end_time='15:00', status='completed')
        for slot in (past, completed):
            self.assertEqual(self.client.post(f'/api/learner/slots/{slot.id}/cancel/').status_code, 400)
        response = self.client.get('/api/learner/lessons/')
        self.assertNotIn(str(other_slot.id), [item['id'] for item in response.data['data']['results']])
        self.assertEqual(self.client.get('/api/learner/lessons/', {'status': 'invalid'}).status_code, 400)

    def test_progress_and_payments(self):
        LessonSlot.objects.create(instructor=self.instructor, learner=self.learner, lesson_date=self.future, start_time='12:00', end_time='13:00', status='completed', progress_note='Good progress')
        Payment.objects.create(learner=self.learner, amount=400, payment_date=timezone.localdate(), payment_method='upi')
        Payment.objects.create(learner=self.other, amount=100, payment_date=timezone.localdate(), payment_method='cash')
        dashboard = self.client.get('/api/learner/dashboard/').data['data']
        self.assertEqual((dashboard['completed_lessons'], dashboard['remaining_lessons']), (1, 9))
        self.assertEqual(dashboard['outstanding_balance'], '600.00')
        progress = self.client.get('/api/learner/progress/').data['data']
        self.assertEqual(progress['notes'][0]['progress_note'], 'Good progress')
        payments = self.client.get('/api/learner/payments/').data['data']
        self.assertEqual(len(payments['payments']), 1)
        self.assertEqual(self.client.post('/api/learner/payments/', {'amount': '1'}, format='json').status_code, 405)
        self.assertEqual(self.client.patch('/api/learner/progress/', {'progress_note': 'Changed'}, format='json').status_code, 405)
