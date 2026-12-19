from uuid import UUID
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from school.models import Profile
class Command(BaseCommand):
    help = 'Create an admin profile for an existing Supabase Auth user.'
    def add_arguments(self, parser):
        parser.add_argument('user_id'); parser.add_argument('name'); parser.add_argument('email')
    def handle(self, *args, **options):
        try:
            user_id = UUID(options['user_id']); validate_email(options['email'])
        except (ValueError, ValidationError): raise CommandError('Provide a valid UUID and email.')
        if Profile.objects.filter(pk=user_id).exists(): raise CommandError('Profile already exists; no role was changed.')
        Profile.objects.create(id=user_id, name=options['name'], email=options['email'], role='admin')
        self.stdout.write(self.style.SUCCESS('Admin profile created. Confirm this UUID belongs to the intended Supabase user.'))
