from django.db import migrations


class PostgresRunSQL(migrations.RunSQL):
    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        if schema_editor.connection.vendor == "postgresql":
            super().database_forwards(app_label, schema_editor, from_state, to_state)

    def database_backwards(self, app_label, schema_editor, from_state, to_state):
        if schema_editor.connection.vendor == "postgresql":
            super().database_backwards(app_label, schema_editor, from_state, to_state)


class Migration(migrations.Migration):
    dependencies = [("scheduling", "0001_initial")]

    operations = [
        PostgresRunSQL("CREATE EXTENSION IF NOT EXISTS btree_gist", migrations.RunSQL.noop),
        PostgresRunSQL(
            """
            ALTER TABLE scheduling_booking
                ADD CONSTRAINT schedule_no_instructor_overlap EXCLUDE USING gist
                    (instructor_id WITH =, tstzrange(starts_at, ends_at, '[)') WITH &&)
                    WHERE (cancelled_at IS NULL),
                ADD CONSTRAINT schedule_no_vehicle_overlap EXCLUDE USING gist
                    (vehicle_id WITH =, tstzrange(starts_at, ends_at, '[)') WITH &&)
                    WHERE (cancelled_at IS NULL),
                ADD CONSTRAINT schedule_no_learner_overlap EXCLUDE USING gist
                    (learner_id WITH =, tstzrange(starts_at, ends_at, '[)') WITH &&)
                    WHERE (cancelled_at IS NULL)
            """,
            """
            ALTER TABLE scheduling_booking
                DROP CONSTRAINT schedule_no_instructor_overlap,
                DROP CONSTRAINT schedule_no_vehicle_overlap,
                DROP CONSTRAINT schedule_no_learner_overlap
            """,
        ),
    ]
