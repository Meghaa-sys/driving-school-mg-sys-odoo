from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models import User
from apps.scheduling.models import Attendance, Instructor
from apps.scheduling.services import SchedulingConflict

from .licensing import StaffRecordsViewSet
from .models import FinanceEvent, InstructorPayRate, Invoice, Payment, PayrollEntry


def record_event(kind, record, actor):
    FinanceEvent.objects.create(kind=kind, record_id=record.pk, created_by=actor)


class CurrencyField(serializers.RegexField):
    def __init__(self):
        super().__init__(r"^[A-Z]{3}\Z")


class MoneyField(serializers.DecimalField):
    def __init__(self):
        super().__init__(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))


class InvoiceSerializer(serializers.ModelSerializer):
    amount = MoneyField()
    currency = CurrencyField()
    paid = serializers.DecimalField(source="paid_total", max_digits=12, decimal_places=2, read_only=True)
    balance = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Invoice
        fields = ("id", "enrollment", "reference", "amount", "currency", "description", "paid", "balance")
        read_only_fields = ("id",)


class PaymentInputSerializer(serializers.Serializer):
    reference = serializers.CharField(max_length=100)
    amount = MoneyField()
    received_on = serializers.DateField()

    def validate_received_on(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Use today's date or an earlier date.")
        return value


class PaymentSerializer(serializers.ModelSerializer):
    currency = serializers.CharField(source="invoice.currency", read_only=True)

    class Meta:
        model = Payment
        fields = ("id", "invoice", "reference", "amount", "currency", "received_on")
        read_only_fields = fields


class InvoiceViewSet(StaffRecordsViewSet):
    queryset = Invoice.objects.all()
    serializer_class = InvoiceSerializer

    def get_queryset(self):
        return super().get_queryset().annotate(paid_total=Sum("payments__amount", default=Decimal("0.00")))

    @transaction.atomic
    def perform_create(self, serializer):
        invoice = serializer.save(created_by=self.request.user)
        invoice.paid_total = Decimal("0.00")
        record_event("invoice_created", invoice, self.request.user)

    @extend_schema(request=PaymentInputSerializer, responses={200: PaymentSerializer, 201: PaymentSerializer})
    @action(detail=True, methods=["post"], url_path="payments")
    @transaction.atomic
    def add_payment(self, request, pk=None):
        serializer = PaymentInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # Lock the base invoice row because the read queryset groups its payments.
        invoice = Invoice.objects.select_for_update().get(pk=self.get_object().pk)
        data = serializer.validated_data
        paid = invoice.payments.aggregate(total=Sum("amount", default=Decimal("0.00")))["total"]
        existing = Payment.objects.filter(reference=data["reference"]).first()
        if existing is None and paid + data["amount"] > invoice.amount:
            raise SchedulingConflict("The payment exceeds the outstanding balance.")
        payment, created = Payment.objects.get_or_create(
            reference=data["reference"],
            defaults={"invoice": invoice, "amount": data["amount"], "received_on": data["received_on"],
                      "created_by": request.user},
        )
        if (payment.invoice_id, payment.amount, payment.received_on) != (invoice.pk, data["amount"], data["received_on"]):
            raise SchedulingConflict("This payment reference has already been used.")
        if created:
            record_event("payment_recorded", payment, request.user)
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @extend_schema(responses=PaymentSerializer(many=True))
    @add_payment.mapping.get
    def list_payments(self, request, pk=None):
        page = self.paginate_queryset(self.get_object().payments.select_related("invoice"))
        return self.get_paginated_response(PaymentSerializer(page, many=True).data)


class InstructorPayRateSerializer(serializers.ModelSerializer):
    per_attended_lesson = MoneyField()
    currency = CurrencyField()

    class Meta:
        model = InstructorPayRate
        fields = ("id", "instructor", "starts_on", "per_attended_lesson", "currency")
        read_only_fields = ("id",)


class InstructorPayRateViewSet(StaffRecordsViewSet):
    allowed_roles = (User.Role.ADMIN,)
    queryset = InstructorPayRate.objects.all()
    serializer_class = InstructorPayRateSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        instructor = Instructor.objects.select_for_update().get(pk=serializer.validated_data["instructor"].pk)
        if instructor.pay_rates.filter(starts_on=serializer.validated_data["starts_on"]).exists():
            raise SchedulingConflict("This instructor already has a rate starting on that date.")
        rate = serializer.save(instructor=instructor, created_by=self.request.user)
        record_event("pay_rate_created", rate, self.request.user)


class PayrollSerializer(serializers.ModelSerializer):
    instructor = serializers.UUIDField(source="attendance.booking.instructor_id", read_only=True)

    class Meta:
        model = PayrollEntry
        fields = ("id", "attendance", "instructor", "rate", "amount", "currency")
        read_only_fields = ("id", "rate", "amount", "currency")
        extra_kwargs = {"attendance": {"validators": []}}


class PayrollViewSet(StaffRecordsViewSet):
    allowed_roles = (User.Role.ADMIN,)
    queryset = PayrollEntry.objects.select_related("attendance__booking")
    serializer_class = PayrollSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        attendance = Attendance.objects.select_for_update().get(pk=serializer.validated_data["attendance"].pk)
        booking = attendance.booking
        if booking.cancelled_at is not None or booking.ends_at > timezone.now():
            raise SchedulingConflict("Record payroll after the attended lesson ends.")
        if PayrollEntry.objects.filter(attendance=attendance).exists():
            raise SchedulingConflict("This attendance record already has a payroll entry.")
        instructor = Instructor.objects.select_for_update().get(pk=booking.instructor_id)
        rate = instructor.pay_rates.filter(starts_on__lte=timezone.localdate(booking.starts_at)).order_by("-starts_on").first()
        if rate is None:
            raise SchedulingConflict("Set a pay rate effective on the lesson date first.")
        entry = serializer.save(
            attendance=attendance, rate=rate, amount=rate.per_attended_lesson, currency=rate.currency,
            created_by=self.request.user,
        )
        record_event("payroll_recorded", entry, self.request.user)
