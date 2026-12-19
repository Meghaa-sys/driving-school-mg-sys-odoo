from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from apps.accounts.administration import AccountViewSet
from apps.accounts.views import LoginView, LogoutView, MeView, PasswordChangeView, RefreshView
from apps.backoffice.audit import AccountAuditView, FinanceAuditView
from apps.backoffice.finance import InstructorPayRateViewSet, InvoiceViewSet, PayrollViewSet
from apps.backoffice.licensing import LicenceViewSet, RtoAppointmentViewSet, RtoSlotViewSet
from apps.backoffice.notifications import NotificationViewSet
from apps.backoffice.reporting import BookingExportView, DashboardView
from apps.enquiries.views import EnquiryViewSet
from apps.scheduling.views import BookingViewSet, InstructorViewSet, InstructorWindowViewSet, LessonCreditViewSet, VehicleViewSet
from apps.training.documents import LearnerDocumentViewSet
from apps.training.exams import PracticeExamViewSet
from apps.training.views import CourseViewSet, EnrollmentViewSet, GuardianLinkViewSet, LearnerViewSet, MyLearnerViewSet
from rest_framework.routers import DefaultRouter

router = DefaultRouter()
router.register("accounts", AccountViewSet)
router.register("enquiries", EnquiryViewSet, basename="enquiry")
router.register("learners", LearnerViewSet, basename="learner")
router.register("courses", CourseViewSet, basename="course")
router.register("enrollments", EnrollmentViewSet, basename="enrollment")
router.register("guardian-links", GuardianLinkViewSet, basename="guardian-link")
router.register("my-learners", MyLearnerViewSet, basename="my-learner")
router.register("instructors", InstructorViewSet)
router.register("vehicles", VehicleViewSet)
router.register("instructor-windows", InstructorWindowViewSet)
router.register("bookings", BookingViewSet)
router.register("learner-documents", LearnerDocumentViewSet)
router.register("practice-exams", PracticeExamViewSet)
router.register("licence-applications", LicenceViewSet)
router.register("rto-slots", RtoSlotViewSet)
router.register("rto-appointments", RtoAppointmentViewSet)
router.register("invoices", InvoiceViewSet)
router.register("payroll", PayrollViewSet)
router.register("instructor-pay-rates", InstructorPayRateViewSet)
router.register("notifications", NotificationViewSet)

urlpatterns = [
    path("api/auth/login/", LoginView.as_view(), name="login"),
    path("api/auth/refresh/", RefreshView.as_view(), name="token-refresh"),
    path("api/auth/logout/", LogoutView.as_view(), name="logout"),
    path("api/auth/me/", MeView.as_view(), name="me"),
    path("api/auth/password/", PasswordChangeView.as_view(), name="password-change"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/dashboard/", DashboardView.as_view(), name="dashboard"),
    path("api/audit/accounts/", AccountAuditView.as_view(), name="account-audit"),
    path("api/audit/finance/", FinanceAuditView.as_view(), name="finance-audit"),
    path("api/reports/bookings.csv", BookingExportView.as_view(), name="booking-export"),
    path("api/enrollments/<uuid:enrollment_id>/lesson-credits/",
         LessonCreditViewSet.as_view({"get": "list", "post": "create"}), name="lesson-credits"),
    path("api/enrollments/<uuid:enrollment_id>/lesson-credits/balance/",
         LessonCreditViewSet.as_view({"get": "balance"}), name="lesson-credit-balance"),
]
urlpatterns += [path("api/", include(router.urls))]
