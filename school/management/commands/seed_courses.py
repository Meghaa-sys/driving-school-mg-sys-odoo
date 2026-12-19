from django.core.management.base import BaseCommand
from school.models import Course
class Command(BaseCommand):
    help = 'Add example courses if no course with the same name exists.'
    def handle(self, *args, **options):
        for name, fee, duration, lessons in [('Two-Wheeler', '3500', 30, 10), ('Car Learner', '7500', 45, 20), ('Car + Licence', '10500', 45, 20), ('Refresher', '700', 60, 1)]:
            Course.objects.get_or_create(name=name, defaults={'fee': fee, 'duration': duration, 'total_lessons': lessons, 'description': 'Per lesson' if name == 'Refresher' else ''})
        self.stdout.write(self.style.SUCCESS('Example courses seeded.'))
