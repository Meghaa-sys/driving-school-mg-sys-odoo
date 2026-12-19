from django.db import migrations


def protect_tables(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    # Only Django accesses these tables. Supabase clients use Auth directly.
    for table in ('courses', 'instructors', 'learners', 'lesson_slots', 'payments',
                  'profiles', 'django_content_type', 'django_migrations'):
        schema_editor.execute(f'ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY')
        schema_editor.execute(f'REVOKE ALL ON public.{table} FROM PUBLIC, anon, authenticated')


class Migration(migrations.Migration):
    dependencies = [('school', '0001_initial'), ('contenttypes', '0002_remove_content_type_name')]
    operations = [migrations.RunPython(protect_tables, migrations.RunPython.noop)]
