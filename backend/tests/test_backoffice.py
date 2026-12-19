from datetime import date, timedelta
from uuid import uuid4

import pytest
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.backoffice.models import FinanceEvent, Notification
from apps.backoffice.tasks import remind_upcoming_lessons
from apps.scheduling.models import Attendance, Booking, Instructor, InstructorWindow, Vehicle
from apps.training.models import Course, Enrollment, Learner


def user(role):
    username = uuid4().hex
    return User.objects.create_user(username=username, email=f"{username}@example.com", role=role)


def enroll(staff):
    learner = Learner.objects.create(user=user(User.Role.LEARNER))
    course = Course.objects.create(name="Road practice", included_lessons=1)
    return Enrollment.objects.create(learner=learner, course=course, course_name=course.name, created_by=staff)


def client_as(account):
    client = APIClient()
    client.force_authenticate(account)
    return client


@pytest.mark.django_db
def test_invoice_payment_idempotency_and_payroll_from_attendance():
    admin = user(User.Role.ADMIN)
    office = user(User.Role.OFFICE)
    enrollment = enroll(office)
    client = client_as(office)
    invoice = client.post("/api/invoices/", {
        "enrollment": str(enrollment.pk), "reference": "INVOICE-1", "amount": "120.10",
        "currency": "INR", "description": "Course fees",
    }, format="json")
    assert invoice.status_code == 201
    assert invoice.data["balance"] == "120.10"
    url = f"/api/invoices/{invoice.data['id']}/"
    payment = {"reference": "PAYMENT-1", "amount": "20.05", "received_on": str(timezone.localdate())}
    assert client.post(url + "payments/", payment, format="json").status_code == 201
    assert client.post(url + "payments/", payment, format="json").status_code == 200
    assert client.post(url + "payments/", dict(payment, reference="PAYMENT-2", amount="100.06"), format="json").status_code == 409
    detail = client.get(url)
    assert detail.data["paid"] == "20.05"
    assert detail.data["balance"] == "100.05"
    assert client.get(url + "payments/").data["count"] == 1

    now = timezone.now()
    lesson = Booking.objects.create(
        enrollment=enrollment, learner=enrollment.learner, created_by=office,
        instructor=Instructor.objects.create(user=user(User.Role.INSTRUCTOR)),
        vehicle=Vehicle.objects.create(registration="TEST-VEHICLE", label="Test car"),
        starts_at=now - timedelta(hours=2), ends_at=now - timedelta(hours=1),
    )
    attendance = Attendance.objects.create(booking=lesson)
    payroll = {"attendance": attendance.pk}
    assert client.post("/api/payroll/", payroll, format="json").status_code == 403
    client.force_authenticate(admin)
    assert client.post("/api/payroll/", payroll, format="json").status_code == 409
    rate = client.post("/api/instructor-pay-rates/", {
        "instructor": str(lesson.instructor_id), "starts_on": str(timezone.localdate(lesson.starts_at)),
        "per_attended_lesson": "50.00", "currency": "INR",
    }, format="json")
    assert rate.status_code == 201
    payout = client.post("/api/payroll/", payroll, format="json")
    assert payout.status_code == 201
    assert payout.data["amount"] == "50.00"
    assert client.post("/api/payroll/", payroll, format="json").status_code == 409
    assert FinanceEvent.objects.count() == 4


@pytest.mark.django_db
def test_test_slot_capacity_and_calendar_based_expiry():
    office = user(User.Role.OFFICE)
    a, b = enroll(office), enroll(office)
    client = client_as(office)
    applications = []
    for number, enrollment in enumerate((a, b)):
        application = client.post("/api/licence-applications/", {
            "learner": str(enrollment.learner_id), "category": "Car", "reference": f"LIC-{number}",
            "eligible_from": "2024-01-31",
        }, format="json")
        assert application.status_code == 201
        applications.append(application.data["id"])
    slot = client.post("/api/rto-slots/", {
        "centre": "Training office test centre", "capacity": 1,
        "starts_at": (timezone.now() + timedelta(days=1)).isoformat(),
    }, format="json")
    assert slot.status_code == 201
    first = client.post("/api/rto-appointments/", {"application": applications[0], "slot": slot.data["id"]}, format="json")
    assert first.status_code == 201
    next_appointment = {"application": applications[1], "slot": slot.data["id"]}
    assert client.post("/api/rto-appointments/", next_appointment, format="json").status_code == 409
    assert client.post(f"/api/rto-appointments/{first.data['id']}/cancel/").status_code == 200
    assert client.post("/api/rto-appointments/", next_appointment, format="json").status_code == 201
    result = client.post(f"/api/licence-applications/{applications[0]}/issue/", {
        "issued_on": "2024-01-31", "validity_months": 1,
    }, format="json")
    assert result.status_code == 200
    assert date.fromisoformat(result.data["expires_on"]) == date(2024, 2, 29)


@pytest.mark.django_db
def test_notifications_reminders_dashboard_and_export_are_account_scoped():
    office = user(User.Role.OFFICE)
    enrollment = enroll(office)
    instructor = Instructor.objects.create(user=user(User.Role.INSTRUCTOR))
    instructor.courses.add(enrollment.course)
    vehicle = Vehicle.objects.create(registration="FIRST-TEST-1", label="Test car")
    start = timezone.now() + timedelta(hours=2)
    end = start + timedelta(hours=1)
    InstructorWindow.objects.create(instructor=instructor, kind="shift", starts_at=start, ends_at=end)
    client = client_as(office)
    credit = client.post(f"/api/enrollments/{enrollment.pk}/lesson-credits/", {
        "request_id": str(uuid4()), "lessons": 1, "reason": "Test booking",
    }, format="json")
    assert credit.status_code == 201
    booking = client.post("/api/bookings/", {
        "enrollment": str(enrollment.pk), "instructor": str(instructor.pk), "vehicle": str(vehicle.pk),
        "starts_at": start.isoformat(), "ends_at": end.isoformat(),
    }, format="json")
    assert booking.status_code == 201
    remind_upcoming_lessons.run()
    remind_upcoming_lessons.run()
    assert Notification.objects.filter(kind=Notification.Kind.REMINDER).count() == 2

    client.force_authenticate(enrollment.learner.user)
    alerts = client.get("/api/notifications/").data["results"]
    assert {record["kind"] for record in alerts} == {"booked", "reminder"}
    assert client.post(f"/api/notifications/{alerts[0]['id']}/mark-read/").data["read_at"]
    dashboard = client.get("/api/dashboard/").data
    assert dashboard["unread_notifications"] == dashboard["upcoming_bookings"] == 1
    assert "operations" not in dashboard
    export = client.get("/api/reports/bookings.csv", HTTP_ACCEPT="text/csv")
    assert booking.data["id"].encode() in b"".join(export.streaming_content)

    client.force_authenticate(user(User.Role.LEARNER))
    assert client.post(f"/api/notifications/{alerts[0]['id']}/mark-read/").status_code == 404
    export = client.get("/api/reports/bookings.csv")
    assert booking.data["id"].encode() not in b"".join(export.streaming_content)


@pytest.mark.django_db
def test_postgres_rejects_rewriting_audit_records():
    if connection.vendor != "postgresql":
        pytest.skip("Requires PostgreSQL audit triggers.")
    actor = user(User.Role.ADMIN)
    event = FinanceEvent.objects.create(kind="payment_recorded", created_by=actor, record_id=uuid4())
    with pytest.raises(IntegrityError), transaction.atomic():
        FinanceEvent.objects.filter(pk=event.pk).update(kind="different")
    with pytest.raises(IntegrityError), transaction.atomic():
        FinanceEvent.objects.filter(pk=event.pk).delete()
