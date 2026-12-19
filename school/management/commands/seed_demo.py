from datetime import time, timedelta
from uuid import NAMESPACE_URL, uuid5

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from school.models import Course, Instructor, Learner, LessonSlot, Payment


def demo_id(key):
    return uuid5(NAMESPACE_URL, f'first-gear/demo/{key}')


def demo_records(today):
    car, bike = demo_id('car'), demo_id('bike')
    ravi, meera = demo_id('ravi'), demo_id('meera')
    yield Course(id=car, name='Car Learner (Demo)', fee=7500, duration=45, total_lessons=20)
    yield Course(id=bike, name='Two-Wheeler (Demo)', fee=3500, duration=30, total_lessons=10)
    for key, name, phone in [
        ('ravi', 'Ravi Kumar', '0000000001'),
        ('meera', 'Meera Rao', '0000000002'),
    ]:
        yield Instructor(id=demo_id(key), name=f'{name} (Demo)', phone=phone,
                         email=f'{key}@example.invalid', self_link_blocked=True)
    for key, name, phone, course, teacher, days in [
        ('ananya', 'Ananya Nair', '0000000003', car, ravi, 5),
        ('arjun', 'Arjun Das', '0000000004', bike, meera, 3),
        ('diya', 'Diya Shah', '0000000005', car, ravi, 1),
    ]:
        yield Learner(id=demo_id(key), name=f'{name} (Demo)', phone=phone,
                      email=f'{key}@example.invalid', address='Demo Street, Bengaluru',
                      course_id=course, instructor_id=teacher, self_link_blocked=True,
                      joined_date=today - timedelta(days=days))
    for key, day, hour, teacher, student, status in [
        ('past', -1, 9, ravi, 'ananya', 'completed'),
        ('morning', 0, 10, ravi, 'ananya', 'booked'),
        ('afternoon', 0, 15, meera, 'arjun', 'booked'),
        ('next', 1, 11, ravi, 'diya', 'booked'),
        ('open', 1, 16, meera, None, 'available'),
    ]:
        yield LessonSlot(
            id=demo_id(key), instructor_id=teacher, learner_id=demo_id(student) if student else None,
            lesson_date=today + timedelta(days=day), start_time=time(hour),
            end_time=time(hour, 45 if teacher == ravi else 30), status=status,
            progress_note='Practised smooth starts and stops.' if status == 'completed' else None,
        )
    for student, amount, method in [('ananya', 3000, 'upi'), ('arjun', 3500, 'cash')]:
        yield Payment(id=demo_id(f'payment-{student}'), learner_id=demo_id(student),
                      payment_date=today - timedelta(days=1), amount=amount,
                      payment_method=method, notes='Demo payment')


class Command(BaseCommand):
    help = 'Add a small demo dataset once, or remove it if unchanged.'

    def add_arguments(self, parser):
        parser.add_argument('--remove', action='store_true')

    @transaction.atomic
    def handle(self, *args, **options):
        first = Course.objects.filter(pk=demo_id('car')).first()
        today = timezone.localdate(first.created_at) if first else timezone.localdate()
        records = list(demo_records(today))
        if not options['remove']:
            if first:
                self.stdout.write('Demo data already exists.')
                return
            for record in records:
                record.save(force_insert=True)
            self.stdout.write('Added demo data.')
            return

        # Reverse dependency order. Refuse to remove edited or linked records.
        for record in reversed(records):
            model = type(record)
            fields = {f.attname: getattr(record, f.attname) for f in model._meta.fields
                      if f.name not in ('created_at', 'updated_at')}
            current = model.objects.select_for_update().filter(pk=record.pk).first()
            if current is None:
                continue
            if any(getattr(current, key) != value for key, value in fields.items()):
                raise CommandError('Demo records have changed. No data was removed.')
            try:
                current.delete()
            except ProtectedError as exc:
                raise CommandError('Other records use the demo data. Nothing was removed.') from exc
        self.stdout.write('Removed demo data.')
