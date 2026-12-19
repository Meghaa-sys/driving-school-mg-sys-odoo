from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from django.core import signing
from django.db import IntegrityError, close_old_connections, connection, connections, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.scheduling.models import Booking, EntitlementEntry, Instructor, InstructorWindow, Vehicle
from apps.scheduling.services import SchedulingConflict, reserve
from apps.training.models import Course, Enrollment, GuardianLink, Learner


def account(name, role):
    return User.objects.create_user(username=name, email=f"{name}@example.com", role=role)


@pytest.fixture
def schedule():
    staff = account("office", User.Role.OFFICE)
    client = APIClient()
    client.force_authenticate(staff)
    course = Course.objects.create(name="Road practice", included_lessons=1)
    learner = Learner.objects.create(user=account("learner", User.Role.LEARNER))
    enrollment = client.post("/api/enrollments/", {"course": str(course.pk), "learner": str(learner.pk)}, format="json")
    assert enrollment.status_code == 201
    teacher = account("teacher", User.Role.INSTRUCTOR)
    instructor = client.post("/api/instructors/", {"user": str(teacher.pk), "courses": [str(course.pk)]}, format="json")
    assert instructor.status_code == 201
    vehicle = client.post("/api/vehicles/", {"registration": "CAR-01", "label": "Car"}, format="json")
    assert vehicle.status_code == 201
    start = timezone.now() + timedelta(days=1)
    end = start + timedelta(hours=1)
    shift = client.post(
        "/api/instructor-windows/",
        {"instructor": instructor.data["id"], "kind": "shift", "starts_at": start.isoformat(),
         "ends_at": (start + timedelta(hours=4)).isoformat()},
        format="json",
    )
    assert shift.status_code == 201
    slot = {
        "enrollment": enrollment.data["id"], "instructor": instructor.data["id"], "vehicle": vehicle.data["id"],
        "starts_at": start.isoformat(), "ends_at": end.isoformat(),
    }
    return client, staff, learner, slot, shift.data["id"]


@pytest.mark.django_db
def test_booking_credit_lifecycle_and_scoped_history(schedule):
    client, staff, learner, slot, shift_id = schedule
    other = account("other", User.Role.LEARNER)
    parent = account("parent", User.Role.PARENT)
    GuardianLink.objects.create(guardian=parent, learner=learner, created_by=staff)
    balance = f"/api/enrollments/{slot['enrollment']}/lesson-credits/balance/"
    Course.objects.update(included_lessons=5)
    assert client.get(balance).data == {"remaining_lessons": 1}
    assert client.post("/api/bookings/availability/", slot, format="json").data["available"]
    created = client.post("/api/bookings/", slot, format="json")
    assert created.status_code == 201
    url = f"/api/bookings/{created.data['id']}/"
    assert client.get(balance).data == {"remaining_lessons": 0}
    assert client.post("/api/bookings/", slot, format="json").status_code == 409
    leave = {k: slot[k] for k in ("instructor", "starts_at", "ends_at")}
    assert client.post("/api/instructor-windows/", dict(leave, kind="leave"), format="json").status_code == 409
    assert client.delete(f"/api/instructor-windows/{shift_id}/").status_code == 409

    start = timezone.now() + timedelta(days=1, hours=2)
    changed = dict(slot, starts_at=start.isoformat(), ends_at=(start + timedelta(hours=1)).isoformat())
    leave.update(starts_at=changed["starts_at"], ends_at=changed["ends_at"], kind="leave")
    blocked = client.post("/api/instructor-windows/", leave, format="json")
    assert blocked.status_code == 201
    assert client.post(url + "reschedule/", changed, format="json").status_code == 409
    assert client.get(url).data["starts_at"] == created.data["starts_at"]
    assert client.delete(f"/api/instructor-windows/{blocked.data['id']}/").status_code == 204
    assert client.post(url + "reschedule/", changed, format="json").status_code == 200
    assert client.get(balance).data["remaining_lessons"] == 0

    for user, expected in ((learner.user, 200), (parent, 200), (other, 404)):
        client.force_authenticate(user)
        assert client.get(url).status_code == expected
        assert client.post(url + "cancel/").status_code == 403
        assert client.post("/api/bookings/", slot, format="json").status_code == 403
    client.force_authenticate(staff)
    assert client.post(url + "cancel/").status_code == 200
    assert client.post(url + "cancel/").status_code == 200
    assert client.get(balance).data["remaining_lessons"] == 1
    history = client.get(url + "history/").data["results"]
    assert [event["kind"] for event in history] == ["created", "rescheduled", "cancelled"]
    assert history[0]["starts_at"] == created.data["starts_at"]
    assert client.post("/api/bookings/", changed, format="json").status_code == 201


@pytest.mark.django_db
def test_manual_credit_grant_is_idempotent(schedule):
    client, _, _, slot, _ = schedule
    url = f"/api/enrollments/{slot['enrollment']}/lesson-credits/"
    grant = {"request_id": str(uuid4()), "lessons": 2, "reason": "Added practice sessions"}
    assert client.post(url, grant, format="json").status_code == 201
    assert client.post(url, grant, format="json").status_code == 200
    assert client.post(url, dict(grant, lessons=3), format="json").status_code == 400
    assert client.get(url + "balance/").data["remaining_lessons"] == 3


@pytest.mark.django_db
def test_attendance_code_expires_and_only_the_booked_learner_can_check_in(schedule, monkeypatch):
    client, _, learner, slot, _ = schedule
    created = client.post("/api/bookings/", slot, format="json")
    assert created.status_code == 201
    booking_id = created.data["id"]
    url = f"/api/bookings/{booking_id}/"
    assert client.post(url + "attendance-token/").status_code == 409

    now = timezone.now()
    Booking.objects.filter(pk=booking_id).update(starts_at=now - timedelta(minutes=1))
    teacher = Instructor.objects.get(pk=slot["instructor"]).user
    client.force_authenticate(teacher)
    assessment = {"score": 82, "notes": "Practised reversing"}
    assert client.post(url + "assessment/", assessment, format="json").status_code == 409
    with monkeypatch.context() as patch:
        patch.setattr(signing.TimestampSigner, "timestamp", lambda self: signing.b62_encode(int(now.timestamp()) - 121))
        expired = client.post(url + "attendance-token/")
    issued = client.post(url + "attendance-token/")
    assert expired.status_code == issued.status_code == 200
    assert issued.data["expires_in_seconds"] == 120
    assert issued["Cache-Control"] == "no-store"

    token = {"token": issued.data["token"]}
    client.force_authenticate(account("unrelated", User.Role.LEARNER))
    assert client.post(url + "check-in/", token, format="json").status_code == 404
    client.force_authenticate(learner.user)
    assert client.post(url + "check-in/", {"token": expired.data["token"]}, format="json").status_code == 400
    assert client.post(url + "check-in/", token, format="json").status_code == 201
    assert client.post(url + "check-in/", token, format="json").status_code == 200
    assert client.get(url + "attendance/").status_code == 200
    assert client.post(url + "assessment/", assessment, format="json").status_code == 403
    client.force_authenticate(teacher)
    assert client.post(url + "assessment/", assessment, format="json").status_code == 201
    assert client.post(url + "assessment/", dict(assessment, score=100), format="json").status_code == 409
    client.force_authenticate(learner.user)
    assert client.get(url + "assessment/").data["score"] == 82


@pytest.mark.django_db(transaction=True)
def test_postgres_concurrent_reservations_debit_once(schedule):
    if connection.vendor != "postgresql":
        pytest.skip("Requires PostgreSQL row locks.")
    _, staff, _, slot, _ = schedule
    enrollment = Enrollment.objects.get(pk=slot["enrollment"])
    instructor = Instructor.objects.get(pk=slot["instructor"])
    vehicle = Vehicle.objects.get(pk=slot["vehicle"])
    start = timezone.now() + timedelta(days=1, minutes=5)
    ready = Barrier(2)

    def attempt(offset):
        close_old_connections()
        try:
            starts_at = start + timedelta(hours=offset)
            ready.wait(timeout=10)
            return reserve(
                enrollment=enrollment, instructor=instructor, vehicle=vehicle, actor=staff,
                starts_at=starts_at, ends_at=starts_at + timedelta(hours=1),
            ).pk
        except SchedulingConflict:
            return None
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(attempt, (0, 2)))
    assert sum(result is not None for result in outcomes) == 1
    assert EntitlementEntry.objects.filter(kind=EntitlementEntry.Kind.BOOKING).count() == 1


@pytest.mark.django_db
def test_postgres_exclusion_blocks_overlaps_outside_service(schedule):
    if connection.vendor != "postgresql":
        pytest.skip("Requires PostgreSQL exclusion constraints.")
    client, staff, _, slot, _ = schedule
    created = client.post("/api/bookings/", slot, format="json")
    assert created.status_code == 201
    fields = Booking.objects.filter(pk=created.data["id"]).values(
        "enrollment_id", "learner_id", "instructor_id", "vehicle_id", "starts_at", "ends_at", "created_by_id",
    ).get()
    second_learner = Learner.objects.create(user=account("second_learner", User.Role.LEARNER))
    second_course = Course.objects.create(name="Second course")
    second_enrollment = Enrollment.objects.create(
        learner=second_learner, course=second_course, course_name=second_course.name, created_by=staff,
    )
    second_instructor = Instructor.objects.create(user=account("second_instructor", User.Role.INSTRUCTOR))
    second_vehicle = Vehicle.objects.create(registration="CAR-02", label="Second car")
    for resource, replacements in (
        ("instructor", {"vehicle_id": second_vehicle.pk, "learner_id": second_learner.pk, "enrollment_id": second_enrollment.pk}),
        ("vehicle", {"instructor_id": second_instructor.pk, "learner_id": second_learner.pk, "enrollment_id": second_enrollment.pk}),
        ("learner", {"instructor_id": second_instructor.pk, "vehicle_id": second_vehicle.pk}),
    ):
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            Booking.objects.create(**dict(fields, **replacements))
        assert error.value.__cause__.diag.constraint_name == f"schedule_no_{resource}_overlap"
    duration = fields["ends_at"] - fields["starts_at"]
    Booking.objects.create(**dict(fields, starts_at=fields["ends_at"], ends_at=fields["ends_at"] + duration))
