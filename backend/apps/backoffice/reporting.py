import csv

from django.db.models import Count, Q
from django.http import StreamingHttpResponse
from django.utils import timezone
from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework import serializers
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.enquiries.models import Enquiry
from apps.scheduling.services import bookings_visible_to
from common.permissions.roles import HasAllowedRole

from .models import Invoice, Notification


class OperationalTotalsSerializer(serializers.Serializer):
    open_enquiries = serializers.IntegerField()
    invoices = serializers.IntegerField()


class DashboardSerializer(serializers.Serializer):
    upcoming_bookings = serializers.IntegerField()
    cancelled_bookings = serializers.IntegerField()
    attended_lessons = serializers.IntegerField()
    unread_notifications = serializers.IntegerField()
    operations = OperationalTotalsSerializer(required=False)


class DashboardView(APIView):
    permission_classes = [HasAllowedRole]
    allowed_roles = tuple(User.Role.values)

    @extend_schema(responses=DashboardSerializer)
    def get(self, request):
        stats = bookings_visible_to(request.user).aggregate(
            upcoming_bookings=Count("pk", filter=Q(cancelled_at__isnull=True, starts_at__gt=timezone.now())),
            cancelled_bookings=Count("pk", filter=Q(cancelled_at__isnull=False)),
            attended_lessons=Count("attendance"),
        )
        stats["unread_notifications"] = Notification.objects.filter(recipient=request.user, read_at__isnull=True).count()
        if request.user.role in (User.Role.ADMIN, User.Role.OFFICE):
            stats["operations"] = {
                "open_enquiries": Enquiry.objects.filter(status__in=[Enquiry.Status.NEW, Enquiry.Status.CONTACTED]).count(),
                "invoices": Invoice.objects.count(),
            }
        return Response(DashboardSerializer(stats).data)


class CSVRenderer(JSONRenderer):
    # Successful responses stream CSV. DRF still renders errors through its usual JSON encoder.
    media_type = "text/csv"
    format = "csv"


class CSVRow:
    def write(self, value):
        return value


def booking_rows(bookings):
    writer = csv.writer(CSVRow())
    yield writer.writerow(("booking_id", "starts_at", "ends_at", "cancelled_at", "checked_in_at"))
    for booking_id, start, end, cancelled, attendance in bookings.values_list(
        "id", "starts_at", "ends_at", "cancelled_at", "attendance__checked_in_at",
    ).iterator():
        yield writer.writerow((
            booking_id, start.isoformat(), end.isoformat(), cancelled.isoformat() if cancelled else "",
            attendance.isoformat() if attendance else "",
        ))


class BookingExportView(APIView):
    permission_classes = [HasAllowedRole]
    allowed_roles = tuple(User.Role.values)
    renderer_classes = [JSONRenderer, CSVRenderer]

    @extend_schema(responses={(200, "text/csv"): OpenApiTypes.STR})
    def get(self, request):
        response = StreamingHttpResponse(booking_rows(bookings_visible_to(request.user)), content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="bookings.csv"'
        response["Cache-Control"] = "private, no-store"
        return response
