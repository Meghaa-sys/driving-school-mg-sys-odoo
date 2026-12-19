import json
from pathlib import Path
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.training.models import Course
from apps.training.serializers import CourseSerializer


class Command(BaseCommand):
    help = "Create or update courses from a JSON list with stable course IDs."

    def add_arguments(self, parser):
        parser.add_argument("catalog", type=Path)

    @transaction.atomic
    def handle(self, *, catalog, **options):
        try:
            rows = json.loads(catalog.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise CommandError(f"Cannot read this JSON catalog: {exc}") from exc
        if not isinstance(rows, list):
            raise CommandError("The catalog must be a JSON list.")
        seen_ids = set()
        allowed_fields = {"id", "name", "description", "included_lessons", "is_active"}
        for index, row in enumerate(rows, start=1):
            if not isinstance(row, dict) or row.keys() - allowed_fields:
                raise CommandError(f"Row {index} has fields outside the course catalog schema.")
            try:
                course_id = UUID(row["id"])
            except (KeyError, ValueError, TypeError, AttributeError) as exc:
                raise CommandError(f"Row {index} needs a valid UUID in its id field.") from exc
            if course_id in seen_ids:
                raise CommandError(f"Row {index} repeats a course ID.")
            seen_ids.add(course_id)
            course = Course.objects.select_for_update().filter(pk=course_id).first()
            serializer = CourseSerializer(course, data=row)
            if not serializer.is_valid():
                raise CommandError(f"Row {index}: {serializer.errors}")
            serializer.save(id=course_id)
        self.stdout.write(f"Imported {len(rows)} courses.")
