import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q


class StaffRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True
        ordering = ("-created_at", "-id")


class LicenceApplication(StaffRecord):
    learner = models.ForeignKey("training.Learner", on_delete=models.PROTECT, related_name="licence_applications")
    category = models.CharField(max_length=60)
    reference = models.CharField(max_length=80, unique=True)
    eligible_from = models.DateField()
    issued_on = models.DateField(null=True)
    expires_on = models.DateField(null=True)
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+")

    class Meta(StaffRecord.Meta):
        constraints = [models.CheckConstraint(
            condition=Q(issued_on__isnull=True, expires_on__isnull=True, issued_by__isnull=True)
            | Q(issued_on__isnull=False, expires_on__isnull=False, issued_by__isnull=False,
                issued_on__gte=F("eligible_from"), expires_on__gte=F("issued_on")),
            name="backoffice_licence_dates",
        )]


class RtoSlot(StaffRecord):
    centre = models.CharField(max_length=120)
    starts_at = models.DateTimeField()
    capacity = models.PositiveSmallIntegerField()

    class Meta(StaffRecord.Meta):
        constraints = [
            models.UniqueConstraint(fields=("centre", "starts_at"), name="backoffice_unique_centre_slot"),
            models.CheckConstraint(condition=Q(capacity__gt=0), name="backoffice_slot_capacity_positive"),
        ]


class RtoAppointment(StaffRecord):
    application = models.ForeignKey(LicenceApplication, on_delete=models.PROTECT, related_name="appointments")
    slot = models.ForeignKey(RtoSlot, on_delete=models.PROTECT, related_name="appointments")
    cancelled_at = models.DateTimeField(null=True)
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+")


class Invoice(StaffRecord):
    enrollment = models.ForeignKey("training.Enrollment", on_delete=models.PROTECT, related_name="invoices")
    reference = models.CharField(max_length=80, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3)
    description = models.CharField(max_length=250)

    @property
    def balance(self):
        return self.amount - self.paid_total

    class Meta(StaffRecord.Meta):
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="backoffice_invoice_positive")]


class Payment(StaffRecord):
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="payments")
    reference = models.CharField(max_length=100, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    received_on = models.DateField()

    class Meta(StaffRecord.Meta):
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="backoffice_payment_positive")]


class InstructorPayRate(StaffRecord):
    instructor = models.ForeignKey("scheduling.Instructor", on_delete=models.PROTECT, related_name="pay_rates")
    starts_on = models.DateField()
    per_attended_lesson = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3)

    class Meta(StaffRecord.Meta):
        constraints = [
            models.UniqueConstraint(fields=("instructor", "starts_on"), name="backoffice_pay_rate_start_unique"),
            models.CheckConstraint(condition=Q(per_attended_lesson__gt=0), name="backoffice_pay_rate_positive"),
        ]


class PayrollEntry(StaffRecord):
    attendance = models.OneToOneField("scheduling.Attendance", on_delete=models.PROTECT, related_name="payroll_entry")
    rate = models.ForeignKey(InstructorPayRate, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3)

    class Meta(StaffRecord.Meta):
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="backoffice_payroll_positive")]


class FinanceEvent(StaffRecord):
    kind = models.CharField(max_length=24)
    record_id = models.UUIDField()


class Notification(models.Model):
    class Kind(models.TextChoices):
        BOOKED = "booked", "Lesson booked"
        MOVED = "moved", "Lesson rescheduled"
        CANCELLED = "cancelled", "Lesson cancelled"
        REMINDER = "reminder", "Upcoming lesson"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="notifications")
    booking = models.ForeignKey("scheduling.Booking", on_delete=models.PROTECT)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    scheduled_for = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ("-created_at", "-id")
        indexes = [models.Index(fields=("recipient", "-created_at", "-id"))]
        constraints = [models.UniqueConstraint(
            fields=("recipient", "booking", "scheduled_for"),
            condition=Q(kind="reminder"), name="backoffice_reminder_once",
        )]

    @classmethod
    def record_booking_change(cls, booking, kind, previous_instructor_user_id=None):
        recipients = {booking.learner.user_id, booking.instructor.user_id}
        if previous_instructor_user_id is not None:
            recipients.add(previous_instructor_user_id)
        cls.objects.bulk_create([
            cls(recipient_id=recipient, booking=booking, kind=kind, scheduled_for=booking.starts_at)
            for recipient in recipients
        ])
